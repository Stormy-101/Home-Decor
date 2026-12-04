from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from orders.models import Order
from .daraja import get_access_token, initiate_stk_push
from .models import PaymentAttempt


@override_settings(MPESA_CALLBACK_TOKEN="test-callback-token")
class MpesaPaymentApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.customer = User.objects.create_user(username="pay@example.test", email="pay@example.test", password="test-password-123")
        self.other = User.objects.create_user(username="other-pay@example.test", email="other-pay@example.test", password="test-password-123")
        self.order = Order.objects.create(
            customer=self.customer, address_snapshot={"county": "Nairobi", "town": "Nairobi"},
            payment_method=Order.PaymentMethod.MPESA, subtotal=Decimal("1000.00"),
            delivery_fee=Decimal("100.00"), discount=Decimal("0.00"), grand_total=Decimal("1100.00"),
        )
        self.client.force_authenticate(user=self.customer)
        self.url = f"/api/payments/orders/{self.order.pk}/stk-push/"

    @staticmethod
    def accepted(checkout="ws_CO_TEST", merchant="merchant-test"):
        return {"ResponseCode": "0", "MerchantRequestID": merchant,
                "CheckoutRequestID": checkout, "CustomerMessage": "Success. Request accepted for processing"}

    def start(self, checkout="ws_CO_TEST", merchant="merchant-test"):
        with patch("payments.views.initiate_stk_push", return_value=self.accepted(checkout, merchant)) as push:
            response = self.client.post(self.url, {"phone_number": "0712345678", "amount": 1}, format="json")
        return response, push

    def callback(self, *, result=0, checkout="ws_CO_TEST", merchant="merchant-test", amount=1100,
                 phone=254712345678, receipt="QWERTY12345"):
        metadata = [{"Name": "Amount", "Value": amount}, {"Name": "PhoneNumber", "Value": phone}]
        if receipt:
            metadata.append({"Name": "MpesaReceiptNumber", "Value": receipt})
        metadata.append({"Name": "TransactionDate", "Value": 20261127123045})
        return self.client.post(f"/api/payments/daraja/callback/test-callback-token/", {
            "Body": {"stkCallback": {"MerchantRequestID": merchant, "CheckoutRequestID": checkout,
                    "ResultCode": result, "ResultDesc": "Provider result", "CallbackMetadata": {"Item": metadata}}}
        }, format="json")

    def test_stk_acceptance_does_not_mark_order_paid_and_amount_comes_from_order(self):
        response, push = self.start()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(push.call_args.args[0].amount, Decimal("1100.00"))
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PENDING)
        self.assertEqual(response.data["attempts"][0]["status"], PaymentAttempt.Status.PENDING)

    def test_success_callback_is_independently_verified_and_duplicate_is_idempotent(self):
        self.start()
        query_result = {"ResultCode": 0, "ResultDesc": "The service request is processed successfully.", "CheckoutRequestID": "ws_CO_TEST"}
        with patch("payments.views.query_stk_push", return_value=query_result) as query:
            verified = self.client.post(f"/api/payments/orders/{self.order.pk}/status/", {}, format="json")
            self.assertEqual(verified.data["payment_status"], Order.PaymentStatus.PAID)
            self.callback()
            self.order.refresh_from_db()
            self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)
            attempt = PaymentAttempt.objects.get(order=self.order)
            self.assertEqual(attempt.status, PaymentAttempt.Status.SUCCEEDED)
            self.assertEqual(attempt.mpesa_receipt_number, "QWERTY12345")
            self.callback()
            query.assert_called_once()
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.PAID)

    def test_failed_cancelled_and_amount_mismatch_callbacks(self):
        self.start()
        self.callback(result=1, receipt=None)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.FAILED)
        self.assertEqual(PaymentAttempt.objects.get(order=self.order).status, PaymentAttempt.Status.FAILED)

        self.order.payment_status = Order.PaymentStatus.PENDING
        self.order.save(update_fields=("payment_status",))
        second = PaymentAttempt.objects.create(order=self.order, phone_number="254712345678", amount=Decimal("1100.00"),
                                               status=PaymentAttempt.Status.PENDING, merchant_request_id="merchant-2",
                                               checkout_request_id="ws_CO_CANCEL")
        self.callback(result=1032, checkout="ws_CO_CANCEL", merchant="merchant-2", receipt=None)
        second.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(second.status, PaymentAttempt.Status.CANCELLED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.FAILED)

        self.order.payment_status = Order.PaymentStatus.PENDING
        self.order.save(update_fields=("payment_status",))
        third = PaymentAttempt.objects.create(order=self.order, phone_number="254712345678", amount=Decimal("1100.00"),
                                              status=PaymentAttempt.Status.PENDING, merchant_request_id="merchant-3",
                                              checkout_request_id="ws_CO_WRONG_AMOUNT")
        with patch("payments.views.query_stk_push") as query:
            self.callback(checkout="ws_CO_WRONG_AMOUNT", merchant="merchant-3", amount=1, receipt="WRONGAMOUNT1")
            query.assert_not_called()
        third.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(third.status, PaymentAttempt.Status.FAILED)
        self.assertEqual(self.order.payment_status, Order.PaymentStatus.FAILED)
        self.assertNotEqual(self.order.payment_status, Order.PaymentStatus.PAID)

    def test_invalid_phone_and_customer_ownership_are_enforced(self):
        invalid = self.client.post(self.url, {"phone_number": "12345"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(PaymentAttempt.objects.count(), 0)
        outsider = APIClient()
        outsider.force_authenticate(user=self.other)
        self.assertEqual(outsider.post(self.url, {"phone_number": "0712345678"}, format="json").status_code, 404)
        self.assertEqual(outsider.get(f"/api/payments/orders/{self.order.pk}/status/").status_code, 404)
        # Public guest payment endpoints hide orders unless reference and phone both match.
        self.assertEqual(APIClient().post(self.url, {"phone_number": "0712345678"}, format="json").status_code, 404)

    def test_customer_can_retry_after_cancellation_and_verify_status(self):
        first, _ = self.start("ws_CO_RETRY_1", "merchant-retry-1")
        self.assertEqual(first.status_code, 201)
        self.callback(result=1032, checkout="ws_CO_RETRY_1", merchant="merchant-retry-1", receipt=None)
        second, _ = self.start("ws_CO_RETRY_2", "merchant-retry-2")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertEqual(PaymentAttempt.objects.filter(order=self.order).count(), 2)
        self.assertEqual(second.data["attempts"][0]["status"], PaymentAttempt.Status.PENDING)
        with patch("payments.views.query_stk_push", return_value={"ResultCode": 0, "ResultDesc": "Verified", "CheckoutRequestID": "ws_CO_RETRY_2"}):
            verified = self.client.post(f"/api/payments/orders/{self.order.pk}/status/", {}, format="json")
        self.assertEqual(verified.data["payment_status"], Order.PaymentStatus.PAID)


@override_settings(
    MPESA_CONSUMER_KEY="sandbox-key", MPESA_CONSUMER_SECRET="sandbox-secret",
    MPESA_BUSINESS_SHORTCODE="174379", MPESA_PASSKEY="sandbox-passkey",
    MPESA_CALLBACK_URL="https://example.test/api/payments/daraja/callback",
    MPESA_CALLBACK_TOKEN="random-callback-token", MPESA_ENVIRONMENT="sandbox",
)
class DarajaServiceTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="daraja-test", email="daraja@example.test", password="test-password-123")
        self.order = Order.objects.create(customer=self.user, address_snapshot={}, payment_method=Order.PaymentMethod.MPESA,
                                          subtotal=Decimal("100.00"), delivery_fee=Decimal("0.00"),
                                          discount=Decimal("0.00"), grand_total=Decimal("100.00"))
        self.attempt = PaymentAttempt.objects.create(order=self.order, phone_number="254712345678", amount=Decimal("100.00"))

    def test_oauth_uses_sandbox_host_and_basic_credentials(self):
        response = BytesIO(b'{"access_token":"sandbox-access","expires_in":"3600"}')
        with patch("payments.daraja.urlopen", return_value=response) as open_url:
            token = get_access_token()
        request = open_url.call_args.args[0]
        self.assertEqual(token, "sandbox-access")
        self.assertTrue(request.full_url.startswith("https://sandbox.safaricom.co.ke/oauth/v1/generate"))
        self.assertTrue(request.get_header("Authorization").startswith("Basic "))

    def test_stk_payload_uses_db_amount_and_secret_callback_token(self):
        with patch("payments.daraja.get_access_token", return_value="sandbox-access"), \
             patch("payments.daraja._request_json", return_value={"ResponseCode": "0", "CheckoutRequestID": "ws_CO"}) as send:
            initiate_stk_push(self.attempt)
        args = send.call_args.kwargs
        self.assertTrue(send.call_args.args[0].startswith("https://sandbox.safaricom.co.ke/mpesa/stkpush/"))
        self.assertEqual(args["payload"]["Amount"], 100)
        self.assertEqual(args["payload"]["PhoneNumber"], "254712345678")
        self.assertTrue(args["payload"]["CallBackURL"].endswith("/random-callback-token/"))
