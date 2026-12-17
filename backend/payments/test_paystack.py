import hashlib
import hmac
import json
import time
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from orders.models import Order
from .models import PaystackTransaction, PaystackWebhookEvent
from .paystack import PaystackError, initialize_transaction


@override_settings(
    PAYSTACK_SECRET_KEY="sk_test_paystack-test-key",
    PAYSTACK_WEBHOOK_SECRET_TEST="whsec_test-webhook-secret",
    PAYSTACK_WEBHOOK_SECRET_LIVE="whsec_live-fixture",
    PAYSTACK_WEBHOOK_LEGACY=False,
    PAYSTACK_CALLBACK_URL="https://shop.example.test/payments/paystack/return",
    PAYSTACK_CURRENCY="KES",
)
class PaystackGuestPaymentTests(APITestCase):
    def setUp(self):
        self.order = Order.objects.create(
            customer=None, guest_name="Guest", guest_email="guest@example.test", guest_phone="254712345678",
            address_snapshot={"county": "Nairobi", "town": "Nairobi"},
            payment_method=Order.PaymentMethod.CARD, subtotal=Decimal("1200.00"),
            delivery_fee=Decimal("50.00"), discount=Decimal("0.00"), grand_total=Decimal("1250.00"),
        )
        self.credentials = {"order_reference": self.order.order_number, "email": "guest@example.test",
                            "phone_number": "0712 345 678"}
        self.initialize_url = f"/api/payments/paystack/orders/{self.order.pk}/initialize/"
        self.verify_url = f"/api/payments/paystack/orders/{self.order.pk}/verify/"
        self.reference = "VD-TEST-REFERENCE-1234567890"

    @staticmethod
    def valid_transaction(transaction_reference, *, status_value="success", amount=125000, currency="KES", email="guest@example.test", channel="card", **overrides):
        data = {"id": 99001, "domain": "test", "reference": transaction_reference, "status": status_value,
                "amount": amount, "currency": currency, "channel": channel,
                "gateway_response": "Successful", "customer": {"email": email}}
        data.update(overrides)
        return data

    def create_transaction(self, *, reference=None, status_value=PaystackTransaction.Status.PENDING):
        return PaystackTransaction.objects.create(
            order=self.order, reference=reference or self.reference, amount=self.order.grand_total,
            currency="KES", email="guest@example.test", authorization_url="https://checkout.paystack.com/access",
            status=status_value,
        )

    @patch("payments.views.initialize_transaction")
    def test_guest_initialization_uses_server_amount_and_test_hosted_checkout(self, initialize):
        initialize.side_effect = lambda **kwargs: {"authorization_url": "https://checkout.paystack.com/access", "reference": kwargs["reference"]}
        response = self.client.post(self.initialize_url, self.credentials, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        initialize.assert_called_once_with(email="guest@example.test", amount_minor=125000,
                                           reference=response.data["reference"],
                                           callback_url=f"https://shop.example.test/payments/paystack/return?order_id={self.order.pk}",
                                           order_number=self.order.order_number)
        self.assertEqual(response.data["status"], PaystackTransaction.Status.PENDING)
        self.assertEqual(self.order.paystack_transactions.count(), 1)

    @patch("payments.views.verify_transaction")
    def test_server_verification_marks_paid_once_after_exact_amount_currency_email_and_reference_match(self, verify):
        self.create_transaction()
        verify.return_value = self.valid_transaction(self.reference)
        response = self.client.post(self.verify_url, {**self.credentials, "reference": self.reference}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(response.data["status"], PaystackTransaction.Status.SUCCESS)
        self.assertEqual(verify.call_count, 1)
        second = self.client.post(self.verify_url, {**self.credentials, "reference": self.reference}, format="json")
        self.assertEqual(second.data["status"], PaystackTransaction.Status.SUCCESS)
        self.assertEqual(verify.call_count, 1)

    @patch("payments.views.verify_transaction")
    def test_mismatched_amount_or_currency_never_marks_order_paid(self, verify):
        cases = (
            ("VD-TEST-AMOUNT", {"amount": 1}),
            ("VD-TEST-CURRENCY", {"currency": "USD"}),
            ("VD-TEST-EMAIL", {"email": "someone-else@example.test"}),
            ("VD-TEST-REFERENCE", {"reference": "different-reference"}),
            ("VD-TEST-DOMAIN", {"domain": "live"}),
            ("VD-TEST-CHANNEL", {"channel": "bank"}),
        )
        for index, (invalid_reference, invalid_fields) in enumerate(cases):
            with self.subTest(reference=invalid_reference):
                reference = f"VD-TEST-VALIDATE-{index}"
                self.create_transaction(reference=reference)
                verify.return_value = self.valid_transaction(reference, **invalid_fields)
                response = self.client.post(self.verify_url, {**self.credentials, "reference": reference}, format="json")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["status"], PaystackTransaction.Status.FAILED)
                self.order.refresh_from_db()
                self.assertNotEqual(self.order.payment_status, Order.PaymentStatus.PAID)
                self.order.payment_status = Order.PaymentStatus.PENDING
                self.order.save(update_fields=("payment_status",))

    @patch("payments.views.verify_transaction")
    def test_abandoned_and_pending_statuses_are_saved_without_marking_paid(self, verify):
        item = self.create_transaction()
        verify.return_value = self.valid_transaction(self.reference, status_value="abandoned")
        abandoned = self.client.post(self.verify_url, {**self.credentials, "reference": self.reference}, format="json")
        self.assertEqual(abandoned.data["status"], PaystackTransaction.Status.ABANDONED)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.FAILED)
        item.status = PaystackTransaction.Status.PENDING
        item.save(update_fields=("status",))
        self.order.payment_status = Order.PaymentStatus.PENDING
        self.order.save(update_fields=("payment_status",))
        verify.return_value = self.valid_transaction(self.reference, status_value="ongoing")
        pending = self.client.post(self.verify_url, {**self.credentials, "reference": self.reference}, format="json")
        self.assertEqual(pending.data["status"], PaystackTransaction.Status.PENDING)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PENDING)

    @patch("payments.views.initialize_transaction", side_effect=PaystackError("offline"))
    def test_network_failure(self, initialize):
        self.assertEqual(self.client.post(self.initialize_url, self.credentials).status_code, 503)
        self.assertEqual(self.order.paystack_transactions.get().status, "failed")

    @patch("payments.views.verify_transaction")
    def test_invalid_reference_and_terminal_states(self, verify):
        self.create_transaction()
        body = dict(self.credentials, reference="unknown")
        self.assertEqual(self.client.post(self.verify_url, body).status_code, 404)
        verify.assert_not_called()
        body["reference"] = self.reference
        for state, expected in (("failed", "failed"), ("cancelled", "abandoned"), ("pending", "pending")):
            verify.return_value = self.valid_transaction(self.reference, status_value=state)
            self.assertEqual(self.client.post(self.verify_url, body).data["status"], expected)

    @override_settings(PAYSTACK_SECRET_KEY="sk_live_mock", PAYSTACK_WEBHOOK_SECRET_LIVE="", PAYSTACK_WEBHOOK_LEGACY=True)
    @patch("payments.views.verify_transaction")
    def test_legacy_signature_and_retry_after_pending(self, verify):
        self.create_transaction()
        raw = json.dumps({"event": "charge.success", "data": {"reference": self.reference}}).encode()
        def post(signature):
            return self.client.generic("POST", "/api/payments/paystack/webhook/", raw,
                                       content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=signature)
        signature = hmac.new(b"sk_live_mock", raw, hashlib.sha512).hexdigest()
        self.assertEqual(post("0" * 128).status_code, 401)
        verify.side_effect = [self.valid_transaction(self.reference, domain="live", status_value=state)
                              for state in ("pending", "success")]
        self.assertEqual(post(signature).status_code, 503)
        self.assertFalse(PaystackWebhookEvent.objects.exists())
        self.assertEqual(post(signature).status_code, 200)
        self.assertEqual(post(signature).data["status"], "duplicate")

    @patch("payments.views.verify_transaction")
    @patch("payments.views.initialize_transaction")
    def test_guest_cart_survives_until_verified(self, initialize, verify):
        from uuid import uuid4
        from categories.models import Category
        from products.models import Product, ProductVariant
        from orders.models import DeliveryZone

        product = Product.objects.create(name="Lamp", price="1200", category=Category.objects.create(name="Lighting"))
        variant = ProductVariant.objects.create(product=product, colour="Red", sku="LAMP", stock_quantity=3)
        DeliveryZone.objects.create(county="Nairobi", town="", fee="50")
        self.client.credentials(HTTP_X_GUEST_TOKEN=str(uuid4()))
        self.client.post("/api/cart/items/", {"variant_id": variant.pk, "quantity": 1})
        payload = dict(self.credentials, name="Guest", county="Nairobi", town="West", payment_method="card")
        order = self.client.post("/api/orders/checkout/", payload)
        self.assertEqual(order.status_code, 201, order.data)
        self.assertEqual(self.client.post("/api/orders/checkout/", payload).status_code, 400)
        self.assertEqual(len(self.client.get("/api/cart/").data["items"]), 1)
        base = f"/api/payments/paystack/orders/{order.data['id']}/"
        body = dict(self.credentials, order_reference=order.data["order_number"], amount=1)
        initialize.side_effect = lambda **kw: dict(reference=kw["reference"], authorization_url="https://checkout.paystack.com/a")
        started = self.client.post(base + "initialize/", body)
        self.assertEqual(initialize.call_args.kwargs["amount_minor"], 125000)
        body["reference"] = started.data["reference"]
        verify.return_value = self.valid_transaction(body["reference"])
        self.assertEqual(self.client.post(base + "verify/", body).data["status"], "success")
        self.assertEqual(self.client.get("/api/cart/").data["items"], [])

    def signed_webhook(self, body, secret=b"whsec_test-webhook-secret", offset=0):
        raw = body if isinstance(body, bytes) else json.dumps(body, separators=(",", ":")).encode()
        timestamp = str(int(time.time()) + offset)
        signature = hmac.new(secret, timestamp.encode() + b"." + raw, hashlib.sha512).hexdigest()
        return raw, f"t={timestamp},v1=whk_fixture:{signature}"

    def deliver(self, raw, signature=None, **headers):
        if signature is not None:
            headers["HTTP_PAYSTACK_SIGNATURE"] = signature
        return self.client.generic("POST", "/api/payments/paystack/webhook/", raw,
                                   content_type="application/json", **headers)

    @override_settings(PAYSTACK_SECRET_KEY="sk_live_mock")
    @patch("payments.views.verify_transaction")
    def test_live_webhook_uses_only_live_secret_and_accepts_multiple_signatures(self, verify):
        self.create_transaction()
        verify.return_value = self.valid_transaction(self.reference, domain="live")
        raw, test_signature = self.signed_webhook({"event": "charge.success", "data": {"reference": self.reference}})
        self.assertEqual(self.deliver(raw, test_signature).status_code, 401)
        _, signature = self.signed_webhook(raw, b"whsec_live-fixture")
        signature = "v1=whk_old:" + "0" * 128 + ",v2=ignored," + signature
        result = self.deliver(raw, signature, HTTP_X_PAYSTACK_SIGNATURE="ignored")
        self.assertEqual(result.data["status"], "processed")
        verify.assert_called_once_with(self.reference)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)

    @patch("payments.views.verify_transaction")
    def test_missing_modified_expired_and_invalid_signatures(self, verify):
        self.create_transaction()
        raw, signature = self.signed_webhook({"event": "charge.success", "data": {"reference": self.reference}})
        for value in (None, "bad", signature.replace("whk_", "wrong_"), signature + ",t=0",
                      self.signed_webhook(raw, offset=-310)[1], self.signed_webhook(raw, offset=310)[1],
                      self.signed_webhook(raw, b"whsec_live-fixture")[1]):
            self.assertEqual(self.deliver(raw, value).status_code, 401)
        self.assertEqual(self.deliver(raw + b" ", signature).status_code, 401)
        legacy = hmac.new(b"sk_test_paystack-test-key", raw, hashlib.sha512).hexdigest()
        for value in (None, "bad"):
            self.assertEqual(self.deliver(raw, value, HTTP_X_PAYSTACK_SIGNATURE=legacy).status_code, 401)
        verify.assert_not_called()
        self.assertFalse(PaystackWebhookEvent.objects.exists())

    @override_settings(PAYSTACK_WEBHOOK_SECRET_TEST="")
    def test_missing_mode_secret_fails_closed(self):
        self.assertEqual(self.deliver(*self.signed_webhook({}, b"whsec_live-fixture")).status_code, 503)

    @patch("payments.views.verify_transaction")
    def test_signed_malformed_payloads_are_rejected_after_authentication(self, verify):
        for body in (b"{", b"", [], {}, {"event": "charge.success", "data": []},
                     {"event": "charge.success", "data": {}},
                     {"event": "charge.success", "data": {"reference": 12}}):
            self.assertEqual(self.deliver(*self.signed_webhook(body)).status_code, 400)
        self.assertEqual(self.deliver(b"{").status_code, 401)
        verify.assert_not_called()
        self.assertFalse(PaystackWebhookEvent.objects.exists())

    @patch("payments.views.verify_transaction")
    def test_signed_webhook_verifies_provider_and_is_idempotent(self, verify):
        self.create_transaction()
        verify.return_value = self.valid_transaction(self.reference)
        raw, signature = self.signed_webhook({"event": "charge.success", "data": {"reference": self.reference}})
        client = APIClient()
        first = client.generic("POST", "/api/payments/paystack/webhook/", raw,
                               content_type="application/json", HTTP_PAYSTACK_SIGNATURE=signature)
        self.assertEqual(first.status_code, 200, first.data)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)
        duplicate = client.generic("POST", "/api/payments/paystack/webhook/", raw,
                                   content_type="application/json", HTTP_PAYSTACK_SIGNATURE=signature)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(PaystackWebhookEvent.objects.count(), 1)
        self.assertEqual(verify.call_count, 1)

    def test_webhook_rejects_invalid_signature_and_guest_contact_mismatch(self):
        body = json.dumps({"event": "charge.success", "data": {"reference": self.reference}}).encode()
        denied = APIClient().generic("POST", "/api/payments/paystack/webhook/", body,
                                     content_type="application/json", HTTP_PAYSTACK_SIGNATURE="bad")
        self.assertEqual(denied.status_code, 401)
        mismatch = {**self.credentials, "phone_number": "0711111111"}
        response = APIClient().post(self.initialize_url, mismatch, format="json")
        self.assertEqual(response.status_code, 404)

    @patch("payments.views.initialize_transaction")
    def test_authenticated_order_must_belong_to_request_user(self, initialize):
        owner = get_user_model().objects.create_user(username="paystack-owner", email="owner@example.test")
        outsider = get_user_model().objects.create_user(username="paystack-outsider", email="outsider@example.test")
        order = Order.objects.create(
            customer=owner, guest_name="Owner", guest_email=owner.email, guest_phone="254712345678",
            address_snapshot={}, payment_method=Order.PaymentMethod.CARD, subtotal=Decimal("100.00"),
            delivery_fee=Decimal("0.00"), discount=Decimal("0.00"), grand_total=Decimal("100.00"),
        )
        url = f"/api/payments/paystack/orders/{order.pk}/initialize/"
        owner_client = APIClient(); owner_client.force_authenticate(user=owner)
        initialize.side_effect = lambda **kwargs: {"authorization_url": "https://checkout.paystack.com/access", "reference": kwargs["reference"]}
        response = owner_client.post(url, {"order_reference": order.order_number}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        outsider_client = APIClient(); outsider_client.force_authenticate(user=outsider)
        denied = outsider_client.post(url, {"order_reference": order.order_number}, format="json")
        self.assertEqual(denied.status_code, 404)


@override_settings(PAYSTACK_SECRET_KEY="invalid")
class PaystackCredentialTests(APITestCase):
    def test_invalid_secret_is_rejected_before_network_request(self):
        with self.assertRaises(PaystackError):
            initialize_transaction(email="test@example.test", amount_minor=100, reference="ref",
                                   callback_url="https://example.test/return", order_number="HH-TEST")

    @patch("payments.paystack.urlopen")
    def test_transaction_initialization_sends_only_test_key_and_card_channel(self, open_url):
        from django.test import override_settings as settings_override
        response = BytesIO(b'{"status":true,"data":{"authorization_url":"https://checkout.paystack.com/a","reference":"ref"}}')
        open_url.return_value.__enter__.return_value = response
        with settings_override(PAYSTACK_SECRET_KEY="sk_test_sandbox-secret", PAYSTACK_HTTP_TIMEOUT=7):
            result = initialize_transaction(email="test@example.test", amount_minor=300,
                                            reference="ref", callback_url="https://shop.test/return",
                                            order_number="HH-TEST")
        request = open_url.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(result["reference"], "ref")
        self.assertEqual(request.full_url, "https://api.paystack.co/transaction/initialize")
        self.assertTrue(request.get_header("Authorization").startswith("Bearer sk_test_"))
        self.assertEqual(payload["channels"], ["card"])
        self.assertEqual(payload["amount"], 300)
