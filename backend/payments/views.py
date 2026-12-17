import logging
import re
import hashlib
import hmac
import json
import secrets
import uuid
from decimal import Decimal, InvalidOperation
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from cart.models import CartItem
from orders.models import Order
from orders.views import canonical_phone
from .daraja import DarajaError, initiate_stk_push, normalize_phone_number, parse_transaction_date, query_stk_push
from .models import PaymentAttempt
from .models import PaystackTransaction, PaystackWebhookEvent
from .serializers import PaymentAttemptSerializer
from .paystack import PaystackError, initialize_transaction, verify_transaction, webhook_signature_valid


logger = logging.getLogger(__name__)

ACTIVE_ATTEMPT_STATES = (PaymentAttempt.Status.INITIATING, PaymentAttempt.Status.PENDING, PaymentAttempt.Status.UNKNOWN)
FINAL_ATTEMPT_STATES = (PaymentAttempt.Status.SUCCEEDED, PaymentAttempt.Status.FAILED,
                        PaymentAttempt.Status.CANCELLED, PaymentAttempt.Status.INITIATION_FAILED)


def _order_status(order, attempts=None):
    attempts = attempts if attempts is not None else order.payment_attempts.all()
    return {"order_id": order.pk, "order_number": order.order_number, "grand_total": order.grand_total,
            "payment_method": order.payment_method,
            "payment_status": order.payment_status,
            "attempts": PaymentAttemptSerializer(attempts, many=True).data}


def _contact_for_order(order):
    if order.guest_email or order.guest_phone:
        return order.guest_email, order.guest_phone
    if not order.customer_id:
        return "", ""
    from accounts.models import CustomerProfile
    profile = CustomerProfile.objects.filter(user_id=order.customer_id).first()
    return order.customer.email, profile.phone_number if profile else ""


def _authorize_paystack_order(request, order_id, *, reference, email, phone):
    order = get_object_or_404(Order.objects.select_for_update(), pk=order_id)
    if not str(reference).isascii() or not reference or not hmac.compare_digest(order.order_number.casefold(), str(reference).strip().casefold()):
        get_object_or_404(Order.objects.none(), pk=order_id)
    if request.user.is_authenticated:
        if order.customer_id != request.user.id:
            get_object_or_404(Order.objects.none(), pk=order_id)
        return order
    expected_email, expected_phone = _contact_for_order(order)
    from orders.views import canonical_phone
    if (order.customer_id or not expected_email or not expected_phone or not email or not phone
            or not hmac.compare_digest(expected_email.strip().casefold().encode(), str(email).strip().casefold().encode())
            or not hmac.compare_digest(canonical_phone(expected_phone).encode(), canonical_phone(phone).encode())):
        get_object_or_404(Order.objects.none(), pk=order_id)
    return order


def _paystack_transaction_data(item):
    return {"reference": item.reference, "status": item.status, "amount": item.amount,
            "currency": item.currency, "authorization_url": item.authorization_url,
            "gateway_response": item.gateway_response, "failure_reason": item.failure_reason,
            "paid_at": item.paid_at, "verified_at": item.verified_at}


def _amount_minor(amount):
    scaled = Decimal(amount) * 100
    if scaled != scaled.to_integral_value():
        raise ValueError("Paystack KES amounts must have no more than two decimal places.")
    return int(scaled)


def _mark_card_order_failed_if_final(order):
    if (order.payment_status != Order.PaymentStatus.PAID
            and not PaystackTransaction.objects.filter(
                order=order, status__in=(PaystackTransaction.Status.INITIALIZING, PaystackTransaction.Status.PENDING)
            ).exists()):
        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=("payment_status", "updated_at"))


def _apply_paystack_verification(item, data):
    order = item.order
    if item.status == PaystackTransaction.Status.SUCCESS:
        return
    expected_amount = _amount_minor(item.amount)
    metadata = data.get("metadata") if isinstance(data, dict) else None
    logger.info("Paystack verification attempt %s", item.pk)
    customer_info = data.get("customer") if isinstance(data, dict) else None
    provider_email = customer_info.get("email", "") if isinstance(customer_info, dict) else ""
    checks_ok = (
        isinstance(data, dict)
        and data.get("reference") == item.reference
        and data.get("amount") == expected_amount
        and data.get("currency") == item.currency
        and item.amount == order.grand_total
        and item.currency == "KES"
        and order.payment_method == Order.PaymentMethod.CARD
        and (not metadata or (isinstance(metadata, dict) and metadata.get("order_number") == order.order_number))
        and data.get("domain") == ("live" if settings.PAYSTACK_SECRET_KEY.strip().startswith("sk_live_") else "test")
        and str(provider_email).strip().casefold() == item.email.strip().casefold()
    )
    if not checks_ok:
        item.status = PaystackTransaction.Status.FAILED
        item.failure_reason = "Paystack verification did not match this order's reference, amount, currency, environment, or email."
        item.verified_at = timezone.now()
        item.save(update_fields=("status", "failure_reason", "verified_at", "updated_at"))
        _mark_card_order_failed_if_final(order)
        return

    status_value = str(data.get("status", "")).lower()
    item.provider_transaction_id = str(data.get("id", ""))[:64]
    item.channel = str(data.get("channel", ""))[:32]
    item.gateway_response = str(data.get("gateway_response", ""))[:500]
    item.verified_at = timezone.now()
    item.failure_reason = ""
    if status_value == "success" and item.channel == "card":
        item.status = PaystackTransaction.Status.SUCCESS
        item.paid_at = timezone.now()
        item.save(update_fields=("status", "provider_transaction_id", "channel", "gateway_response",
                                 "failure_reason", "paid_at", "verified_at", "updated_at"))
        if order.payment_status != Order.PaymentStatus.PAID:
            order.payment_status = Order.PaymentStatus.PAID
            order.save(update_fields=("payment_status", "updated_at"))
            quantities = dict(order.items.values_list("variant_id", "quantity"))
            for line in CartItem.objects.select_for_update().filter(reserved_order=order):
                remaining = line.quantity - quantities.get(line.variant_id, 0)
                if remaining > 0:
                    line.quantity = remaining
                    line.reserved_order = None
                    line.save(update_fields=("quantity", "reserved_order", "updated_at"))
                else:
                    line.delete()
    elif status_value in ("abandoned", "cancelled", "canceled"):
        item.status = PaystackTransaction.Status.ABANDONED
        item.failure_reason = "The customer left hosted checkout before completing payment."
        item.save(update_fields=("status", "provider_transaction_id", "channel", "gateway_response",
                                 "failure_reason", "verified_at", "updated_at"))
        _mark_card_order_failed_if_final(order)
    elif status_value in ("failed", "reversed") or (status_value == "success" and item.channel != "card"):
        item.status = PaystackTransaction.Status.FAILED
        item.failure_reason = str(data.get("gateway_response") or "The card payment did not complete.")[:250]
        item.save(update_fields=("status", "provider_transaction_id", "channel", "gateway_response",
                                 "failure_reason", "verified_at", "updated_at"))
        _mark_card_order_failed_if_final(order)
    else:
        item.status = PaystackTransaction.Status.PENDING
        item.save(update_fields=("status", "provider_transaction_id", "channel", "gateway_response",
                                 "verified_at", "updated_at"))


def _result_code(response):
    value = response.get("ResultCode")
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _finish_failure(attempt, result_code, description):
    order = attempt.order
    if attempt.status == PaymentAttempt.Status.SUCCEEDED:
        return
    attempt.result_code = str(result_code or "")[:24]
    attempt.result_description = str(description or "Payment did not complete.")[:500]
    attempt.status = (PaymentAttempt.Status.CANCELLED if str(result_code) == "1032"
                      else PaymentAttempt.Status.FAILED)
    attempt.verified_at = timezone.now()
    attempt.save(update_fields=("result_code", "result_description", "status", "verified_at", "updated_at"))
    has_active = order.payment_attempts.exclude(pk=attempt.pk).filter(status__in=ACTIVE_ATTEMPT_STATES).exists()
    if not has_active and order.payment_status != Order.PaymentStatus.PAID:
        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=("payment_status", "updated_at"))


def _finish_success(attempt, result_code, description, metadata=None):
    order = attempt.order
    metadata = metadata or {}
    receipt = str(metadata.get("MpesaReceiptNumber") or "").strip()
    if receipt:
        used = PaymentAttempt.objects.filter(mpesa_receipt_number=receipt).exclude(pk=attempt.pk).exists()
        if used:
            _finish_failure(attempt, "DUPLICATE_RECEIPT", "Safaricom returned a receipt already linked to another attempt.")
            return
        attempt.mpesa_receipt_number = receipt
    attempt.result_code = str(result_code if result_code is not None else 0)[:24]
    attempt.result_description = str(description or "Payment verified by Safaricom.")[:500]
    attempt.transaction_date = parse_transaction_date(metadata.get("TransactionDate"))
    attempt.status = PaymentAttempt.Status.SUCCEEDED
    attempt.verified_at = timezone.now()
    attempt.save(update_fields=("result_code", "result_description", "mpesa_receipt_number", "transaction_date",
                                "status", "verified_at", "updated_at"))
    # Payment status is a one-way transition to paid; duplicate successful callbacks cannot apply it twice.
    if order.payment_status != Order.PaymentStatus.PAID:
        order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=("payment_status", "updated_at"))


def _apply_query_result(attempt_id, provider_response, metadata=None):
    with transaction.atomic():
        attempt = PaymentAttempt.objects.select_for_update().select_related("order").get(pk=attempt_id)
        order = Order.objects.select_for_update().get(pk=attempt.order_id)
        attempt.order = order
        if order.payment_status == Order.PaymentStatus.PAID:
            if attempt.status != PaymentAttempt.Status.SUCCEEDED and _result_code(provider_response) == 0:
                if provider_response.get("CheckoutRequestID") == attempt.checkout_request_id:
                    _finish_success(attempt, 0, provider_response.get("ResultDesc"), metadata)
            return
        if attempt.status in FINAL_ATTEMPT_STATES:
            return
        code = _result_code(provider_response)
        if code == 0:
            if provider_response.get("CheckoutRequestID") != attempt.checkout_request_id:
                attempt.result_description = "Safaricom status verification returned a different checkout request ID."
                attempt.save(update_fields=("result_description", "updated_at"))
                return
            _finish_success(attempt, code, provider_response.get("ResultDesc"), metadata)
        elif code is not None:
            _finish_failure(attempt, code, provider_response.get("ResultDesc"))
        elif provider_response.get("ResponseCode") not in (None, "0", 0):
            _finish_failure(attempt, provider_response.get("ResponseCode"), provider_response.get("ResponseDescription"))
        else:
            attempt.result_description = str(provider_response.get("ResponseDescription") or
                                             provider_response.get("ResultDesc") or "Payment is still being processed.")[:500]
            attempt.save(update_fields=("result_description", "updated_at"))


class InitiateMpesaPaymentView(APIView):
    permission_classes = (permissions.AllowAny,)

    def get_order(self, request, order_id):
        queryset = Order.objects.select_for_update()
        if request.user.is_authenticated:
            return get_object_or_404(queryset, pk=order_id, customer=request.user)
        reference = str(request.data.get("order_reference", "")).strip()
        phone = canonical_phone(request.data.get("verification_phone", request.data.get("phone_number", "")))
        return get_object_or_404(queryset, pk=order_id, order_number__iexact=reference, guest_phone=phone)

    @transaction.atomic
    def post(self, request, order_id):
        order = self.get_order(request, order_id)
        if order.payment_method != Order.PaymentMethod.MPESA:
            raise ValidationError({"payment_method": "This order was not checked out using M-Pesa."})
        if order.payment_status == Order.PaymentStatus.PAID:
            return Response({"detail": "This order has already been paid."}, status=status.HTTP_409_CONFLICT)
        if order.fulfilment_status == Order.FulfilmentStatus.CANCELLED:
            raise ValidationError({"order": "A cancelled order cannot be paid."})
        try:
            phone_number = normalize_phone_number(request.data.get("phone_number"))
        except ValueError as exc:
            raise ValidationError({"phone_number": str(exc)}) from exc
        if order.grand_total != order.grand_total.to_integral_value() or order.grand_total < 1:
            raise ValidationError({"amount": "M-Pesa requires a whole-number KES total of at least KES 1."})

        latest = order.payment_attempts.order_by("-created_at").first()
        if latest and latest.status in ACTIVE_ATTEMPT_STATES:
            raise ValidationError({"payment": "An STK Push is already pending. Check its status before retrying."})
        attempt = PaymentAttempt.objects.create(order=order, phone_number=phone_number, amount=order.grand_total)
        if order.payment_status != Order.PaymentStatus.PAID:
            order.payment_status = Order.PaymentStatus.PENDING
            order.save(update_fields=("payment_status", "updated_at"))
        try:
            result = initiate_stk_push(attempt)
            attempt.merchant_request_id = str(result.get("MerchantRequestID", ""))[:100]
            attempt.checkout_request_id = str(result["CheckoutRequestID"])[:100]
            attempt.status = PaymentAttempt.Status.PENDING
            attempt.result_description = str(result.get("CustomerMessage") or result.get("ResponseDescription") or
                                              "STK Push sent. Complete the prompt on your phone.")[:500]
            attempt.save(update_fields=("merchant_request_id", "checkout_request_id", "status", "result_description", "updated_at"))
        except DarajaError as exc:
            attempt.status = PaymentAttempt.Status.UNKNOWN if exc.outcome_unknown else PaymentAttempt.Status.INITIATION_FAILED
            attempt.result_description = str(exc)[:500]
            attempt.save(update_fields=("status", "result_description", "updated_at"))
            if not exc.outcome_unknown:
                order.payment_status = Order.PaymentStatus.FAILED
                order.save(update_fields=("payment_status", "updated_at"))
            response_status = status.HTTP_503_SERVICE_UNAVAILABLE
            return Response({"payment": _order_status(order), "detail": str(exc)}, status=response_status)
        return Response(_order_status(order), status=status.HTTP_201_CREATED)


class MpesaPaymentStatusView(APIView):
    permission_classes = (permissions.AllowAny,)

    def _get_order(self, request, order_id):
        queryset = Order.objects.prefetch_related("payment_attempts")
        if request.user.is_authenticated:
            return get_object_or_404(queryset, pk=order_id, customer=request.user)
        reference = request.query_params.get("order_reference", "") if request.method == "GET" else request.data.get("order_reference", "")
        phone = canonical_phone(request.query_params.get("verification_phone", "") if request.method == "GET" else request.data.get("verification_phone", ""))
        return get_object_or_404(queryset, pk=order_id, order_number__iexact=reference, guest_phone=phone)

    def get(self, request, order_id):
        order = self._get_order(request, order_id)
        return Response(_order_status(order))

    def post(self, request, order_id):
        order = self._get_order(request, order_id)
        latest = order.payment_attempts.order_by("-created_at").first()
        if latest is None or latest.status in FINAL_ATTEMPT_STATES or not latest.checkout_request_id:
            return Response(_order_status(order))
        if order.payment_status == Order.PaymentStatus.PAID:
            return Response(_order_status(order))
        try:
            provider_result = query_stk_push(latest)
        except DarajaError as exc:
            return Response({**_order_status(order), "detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        _apply_query_result(latest.pk, provider_result)
        order.refresh_from_db()
        return Response(_order_status(order))


def _paystack_result(request, order_id):
    return _authorize_paystack_order(
        request, order_id,
        reference=request.data.get("order_reference", ""),
        email=request.data.get("email", ""),
        phone=request.data.get("phone_number", ""),
    )


class InitializePaystackView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "paystack"

    @transaction.atomic
    def post(self, request, order_id):
        order = _paystack_result(request, order_id)
        if order.payment_method != Order.PaymentMethod.CARD:
            raise ValidationError({"payment_method": "This order was not placed using card checkout."})
        if order.payment_status == Order.PaymentStatus.PAID:
            return Response({"detail": "This order has already been paid."}, status=status.HTTP_409_CONFLICT)
        if order.fulfilment_status == Order.FulfilmentStatus.CANCELLED:
            raise ValidationError({"order": "A cancelled order cannot be paid."})
        try:
            amount_minor = _amount_minor(order.grand_total)
        except ValueError as exc:
            raise ValidationError({"amount": str(exc)}) from exc
        if amount_minor < 300:
            raise ValidationError({"amount": "Paystack card checkout requires a total of at least KES 3."})
        if not settings.PAYSTACK_CALLBACK_URL:
            return Response({"detail": "Paystack hosted checkout is not configured."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        latest = order.paystack_transactions.order_by("-created_at").first()
        if latest and latest.status == PaystackTransaction.Status.PENDING and latest.authorization_url:
            return Response(_paystack_transaction_data(latest))

        reference = f"VD-{order.pk}-{uuid.uuid4().hex[:20].upper()}"
        customer_email = order.guest_email or (order.customer.email if order.customer_id else "")
        if not customer_email:
            raise ValidationError({"email": "A valid email address is required for Paystack checkout."})
        item = PaystackTransaction.objects.create(order=order, reference=reference, amount=order.grand_total,
                                                   currency=settings.PAYSTACK_CURRENCY, email=customer_email)
        callback_url = settings.PAYSTACK_CALLBACK_URL
        callback_url += ("&" if "?" in callback_url else "?") + f"order_id={order.pk}"
        try:
            response = initialize_transaction(email=item.email, amount_minor=amount_minor, reference=reference,
                                              callback_url=callback_url, order_number=order.order_number)
            authorization_url = str((response or {}).get("authorization_url", ""))
            returned_reference = str((response or {}).get("reference", ""))
            if not authorization_url.startswith("https://checkout.paystack.com/") or returned_reference != reference:
                raise PaystackError("Paystack returned an invalid hosted checkout response.")
        except PaystackError as exc:
            item.status = PaystackTransaction.Status.FAILED
            item.failure_reason = str(exc)[:250]
            item.verified_at = timezone.now()
            item.save(update_fields=("status", "failure_reason", "verified_at", "updated_at"))
            _mark_card_order_failed_if_final(order)
            return Response({"detail": "Paystack could not start card checkout. Please retry."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        item.authorization_url = authorization_url
        item.status = PaystackTransaction.Status.PENDING
        item.save(update_fields=("authorization_url", "status", "updated_at"))
        order.payment_status = Order.PaymentStatus.PENDING
        order.save(update_fields=("payment_status", "updated_at"))
        return Response(_paystack_transaction_data(item), status=status.HTTP_201_CREATED)


class VerifyPaystackView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "paystack"

    @transaction.atomic
    def post(self, request, order_id):
        order = _paystack_result(request, order_id)
        reference = str(request.data.get("reference", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9.=-]{1,80}", reference):
            raise ValidationError({"reference": "Invalid payment reference."})
        item = get_object_or_404(PaystackTransaction.objects.select_for_update(), order=order, reference=reference)
        if item.status == PaystackTransaction.Status.SUCCESS:
            return Response(_paystack_transaction_data(item))
        try:
            verified = verify_transaction(item.reference)
        except PaystackError:
            return Response({"detail": "Paystack verification is temporarily unavailable. Try again shortly."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        _apply_paystack_verification(item, verified)
        item.refresh_from_db()
        return Response(_paystack_transaction_data(item))


class PaystackWebhookView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()

    def post(self, request):
        raw = request.body
        try:
            valid = webhook_signature_valid(raw, request.headers)
        except PaystackError:
            return Response({"detail": "Webhook verification is not configured."}, status=503)
        if not valid:
            return Response({"detail": "Invalid Paystack signature."}, status=401)

        invalid = Response({"detail": "Invalid webhook payload."}, status=400)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            return invalid
        if not isinstance(payload, dict):
            return invalid
        event = payload.get("event")
        data = payload.get("data")
        if not isinstance(event, str) or not event.strip() or not isinstance(data, dict):
            return invalid
        if event != "charge.success":
            return Response({"status": "ignored"})
        reference = data.get("reference")
        if not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z0-9.=-]{1,80}", reference):
            return invalid
        item = PaystackTransaction.objects.filter(reference=reference).select_related("order").first()
        if not item:
            return Response({"status": "ignored"})
        event_key = f"charge.success:{reference}"[:120]
        if PaystackWebhookEvent.objects.filter(event_key=event_key).exists():
            return Response({"status": "duplicate"})
        try:
            verified = verify_transaction(reference)
        except PaystackError:
            return Response({"detail": "Verification temporarily unavailable."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=item.order_id)
            item = PaystackTransaction.objects.select_for_update().get(pk=item.pk)
            item.order = order
            event_record, created = PaystackWebhookEvent.objects.get_or_create(
                event_key=event_key,
                defaults={"event": event, "reference": reference,
                          "payload_hash": hashlib.sha256(raw).hexdigest()},
            )
            if not created:
                return Response({"status": "duplicate"})
            _apply_paystack_verification(item, verified)
            if item.status != PaystackTransaction.Status.SUCCESS:
                transaction.set_rollback(True)
                logger.warning("Unconfirmed Paystack webhook for attempt %s", item.pk)
                return Response({"status": "unconfirmed"}, status=503)
            event_record.processed_at = timezone.now()
            event_record.save(update_fields=("processed_at",))
        return Response({"status": "processed"})


class DarajaCallbackView(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()

    def post(self, request, callback_token):
        expected_token = settings.MPESA_CALLBACK_TOKEN
        if not expected_token or not hmac.compare_digest(str(callback_token), str(expected_token)):
            return Response({"ResultCode": 1, "ResultDesc": "Unauthorized callback."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data.get("Body", {})
        callback = body.get("stkCallback") if isinstance(body, dict) else None
        if not isinstance(callback, dict):
            return Response({"ResultCode": 1, "ResultDesc": "Invalid callback payload."}, status=status.HTTP_400_BAD_REQUEST)
        checkout_id = str(callback.get("CheckoutRequestID", ""))
        merchant_id = str(callback.get("MerchantRequestID", ""))
        try:
            result_code = int(callback.get("ResultCode"))
        except (TypeError, ValueError):
            return Response({"ResultCode": 1, "ResultDesc": "Invalid callback result code."}, status=status.HTTP_400_BAD_REQUEST)
        if not checkout_id or not merchant_id:
            return Response({"ResultCode": 1, "ResultDesc": "Missing callback request identifiers."}, status=status.HTTP_400_BAD_REQUEST)
        attempt = PaymentAttempt.objects.select_related("order").filter(checkout_request_id=checkout_id).first()
        if attempt is None or attempt.merchant_request_id != merchant_id:
            # Acknowledge unknown/replayed identifiers without changing any order.
            return Response({"ResultCode": 0, "ResultDesc": "Accepted."})

        raw_body = request.body or b""
        fingerprint = hashlib.sha256(raw_body).hexdigest()
        already_succeeded = False
        with transaction.atomic():
            attempt = PaymentAttempt.objects.select_for_update().select_related("order").get(pk=attempt.pk)
            order = Order.objects.select_for_update().get(pk=attempt.order_id)
            attempt.order = order
            already_succeeded = attempt.status == PaymentAttempt.Status.SUCCEEDED
            if attempt.status in (PaymentAttempt.Status.FAILED, PaymentAttempt.Status.CANCELLED,
                                  PaymentAttempt.Status.INITIATION_FAILED):
                return Response({"ResultCode": 0, "ResultDesc": "Already processed."})
            attempt.callback_received_at = attempt.callback_received_at or timezone.now()
            attempt.callback_fingerprint = fingerprint
            attempt.result_code = str(result_code)[:24]
            attempt.result_description = str(callback.get("ResultDesc") or "")[:500]
            attempt.save(update_fields=("callback_received_at", "callback_fingerprint", "result_code",
                                        "result_description", "updated_at"))
            if result_code != 0:
                if not already_succeeded:
                    _finish_failure(attempt, result_code, callback.get("ResultDesc"))
                return Response({"ResultCode": 0, "ResultDesc": "Accepted."})

        raw_metadata = callback.get("CallbackMetadata")
        raw_items = raw_metadata.get("Item", []) if isinstance(raw_metadata, dict) else []
        metadata = {str(item.get("Name")): item.get("Value") for item in raw_items if isinstance(item, dict) and item.get("Name")}
        try:
            received_amount = Decimal(str(metadata.get("Amount")))
        except (InvalidOperation, TypeError, ValueError):
            received_amount = None
        try:
            received_phone = normalize_phone_number(metadata.get("PhoneNumber"))
        except ValueError:
            received_phone = ""
        receipt = str(metadata.get("MpesaReceiptNumber") or "").strip()
        if received_amount != attempt.amount or received_phone != attempt.phone_number or not receipt:
            if already_succeeded:
                return Response({"ResultCode": 0, "ResultDesc": "Already verified."})
            with transaction.atomic():
                attempt = PaymentAttempt.objects.select_for_update().select_related("order").get(pk=attempt.pk)
                _finish_failure(attempt, "CALLBACK_MISMATCH", "Safaricom callback details did not match the requested amount, phone, or receipt.")
            return Response({"ResultCode": 0, "ResultDesc": "Accepted."})

        if already_succeeded:
            with transaction.atomic():
                attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt.pk)
                if not attempt.mpesa_receipt_number:
                    receipt_used = PaymentAttempt.objects.filter(mpesa_receipt_number=receipt).exclude(pk=attempt.pk).exists()
                    if not receipt_used:
                        attempt.mpesa_receipt_number = receipt
                        attempt.transaction_date = parse_transaction_date(metadata.get("TransactionDate"))
                        attempt.save(update_fields=("mpesa_receipt_number", "transaction_date", "updated_at"))
            return Response({"ResultCode": 0, "ResultDesc": "Already verified."})

        # Daraja callbacks are not signed. Verify a successful result independently through the authenticated Query API.
        try:
            verified = query_stk_push(attempt)
        except DarajaError:
            return Response({"ResultCode": 0, "ResultDesc": "Accepted; awaiting server verification."})
        if _result_code(verified) == 0:
            _apply_query_result(attempt.pk, verified, metadata)
        elif _result_code(verified) is not None:
            _apply_query_result(attempt.pk, verified, metadata)
        return Response({"ResultCode": 0, "ResultDesc": "Accepted."})
