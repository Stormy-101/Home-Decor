import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import Order
from .daraja import DarajaError, initiate_stk_push, normalize_phone_number, parse_transaction_date, query_stk_push
from .models import PaymentAttempt
from .serializers import PaymentAttemptSerializer


ACTIVE_ATTEMPT_STATES = (PaymentAttempt.Status.INITIATING, PaymentAttempt.Status.PENDING, PaymentAttempt.Status.UNKNOWN)
FINAL_ATTEMPT_STATES = (PaymentAttempt.Status.SUCCEEDED, PaymentAttempt.Status.FAILED,
                        PaymentAttempt.Status.CANCELLED, PaymentAttempt.Status.INITIATION_FAILED)


def _order_status(order, attempts=None):
    attempts = attempts if attempts is not None else order.payment_attempts.all()
    return {"order_id": order.pk, "order_number": order.order_number,
            "payment_status": order.payment_status,
            "attempts": PaymentAttemptSerializer(attempts, many=True).data}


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
    permission_classes = (permissions.IsAuthenticated,)

    @transaction.atomic
    def post(self, request, order_id):
        order = get_object_or_404(Order.objects.select_for_update(), pk=order_id, customer=request.user)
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
    permission_classes = (permissions.IsAuthenticated,)

    def _get_order(self, request, order_id):
        return get_object_or_404(Order.objects.prefetch_related("payment_attempts"), pk=order_id, customer=request.user)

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
