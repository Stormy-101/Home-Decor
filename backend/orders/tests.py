from decimal import Decimal
import uuid
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from accounts.models import CustomerProfile, DeliveryAddress
from categories.models import Category
from products.models import Product, ProductVariant
from .models import DeliveryZone, Order


class CustomerOrderApiTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.customer = User.objects.create_user(username="customer@example.test", email="customer@example.test", password="Secure-test-pass-42")
        self.other = User.objects.create_user(username="other@example.test", email="other@example.test", password="Secure-test-pass-42")
        self.staff = User.objects.create_superuser(username="orders-admin", email="orders-admin@example.test", password="Secure-test-pass-42")
        CustomerProfile.objects.create(user=self.customer, full_name="Customer One", phone_number="0712345678")
        CustomerProfile.objects.create(user=self.other, full_name="Customer Two", phone_number="0798765432")
        self.category = Category.objects.create(name="Order test category")
        self.product = Product.objects.create(name="Order test table", price="2499.50", category=self.category)
        self.variant = ProductVariant.objects.create(product=self.product, colour="Natural", sku="ORDER-TEST-NATURAL", stock_quantity=3)
        self.address = DeliveryAddress.objects.create(user=self.customer, label="Home", county="Kiambu", town="Ruiru", estate="Green Estate")
        self.zone = DeliveryZone.objects.create(county="Kiambu", town="", fee="150.00")
        self.client.force_authenticate(user=self.customer)

    def test_registration_and_jwt_login(self):
        response = self.client.post("/api/accounts/register/", {
            "name": "New Customer", "email": "new@example.test", "phone_number": "0700000000",
            "password": "A-long-unique-pass-732!",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIn("access", response.data)
        self.assertEqual(response.data["customer"]["email"], "new@example.test")
        login = self.client.post("/api/token/", {"username": "new@example.test", "password": "A-long-unique-pass-732!"}, format="json")
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn("access", login.data)

    def test_cart_stock_validation_and_customer_isolation(self):
        response = self.client.post("/api/cart/items/", {"variant_id": self.variant.pk, "quantity": 2}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["line_subtotal"], Decimal("4999.00"))
        self.assertEqual(self.client.post("/api/cart/items/", {"variant_id": self.variant.pk, "quantity": 2}, format="json").status_code, 400)
        self.assertEqual(self.client.get("/api/cart/").data["items"][0]["quantity"], 2)
        cart_line_id = response.data["id"]
        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.client.get("/api/cart/").data["items"], [])
        self.assertEqual(self.client.delete(f"/api/cart/items/{cart_line_id}/").status_code, 404)

    def test_delivery_addresses_are_owned_by_the_customer(self):
        created = self.client.post("/api/addresses/", {
            "label": "Office", "county": "Nairobi", "town": "Westlands", "estate": "Parklands",
            "building": "House 8", "street": "Market Road", "delivery_instructions": "Call on arrival",
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        other_client = self.client_class()
        other_client.force_authenticate(user=self.other)
        self.assertEqual(other_client.get(f"/api/addresses/{created.data['id']}/").status_code, 404)
        self.assertEqual(len(other_client.get("/api/addresses/").data), 0)

    def test_checkout_uses_database_prices_reserves_stock_and_cancellation_restores_once(self):
        self.client.post("/api/cart/items/", {"variant_id": self.variant.pk, "quantity": 2}, format="json")
        response = self.client.post("/api/orders/checkout/", {
            "address_id": self.address.pk, "payment_method": "cash_on_delivery",
            "subtotal": "0.01", "delivery_fee": "0.00", "grand_total": "0.01",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["subtotal"], "4999.00")
        self.assertEqual(response.data["delivery_fee"], "150.00")
        self.assertEqual(response.data["grand_total"], "5149.00")
        self.assertEqual(response.data["items"][0]["unit_price"], "2499.50")
        self.assertEqual(response.data["address_snapshot"]["town"], "Ruiru")
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 1)
        order_id = response.data["id"]

        self.client.force_authenticate(user=self.other)
        self.assertEqual(self.client.get(f"/api/orders/{order_id}/").status_code, 404)
        self.assertFalse(any(order["id"] == order_id for order in self.client.get("/api/orders/").data))

        self.client.force_authenticate(user=self.staff)
        cancelled = self.client.patch(f"/api/admin/orders/{order_id}/fulfilment/", {"fulfilment_status": "cancelled"}, format="json")
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 3)
        self.client.patch(f"/api/admin/orders/{order_id}/fulfilment/", {"fulfilment_status": "cancelled"}, format="json")
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 3)

    def test_checkout_rechecks_stock_and_requires_configured_zone(self):
        self.client.post("/api/cart/items/", {"variant_id": self.variant.pk, "quantity": 2}, format="json")
        self.variant.stock_quantity = 1
        self.variant.save(update_fields=("stock_quantity",))
        response = self.client.post("/api/orders/checkout/", {"address_id": self.address.pk}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_quantity, 1)

    def test_guest_cart_checkout_and_phone_verified_tracking(self):
        token = str(uuid.uuid4())
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_X_GUEST_TOKEN=token)
        added = self.client.post("/api/cart/items/", {"variant_id": self.variant.pk, "quantity": 1}, format="json")
        self.assertEqual(added.status_code, 201, added.data)
        checkout = self.client.post("/api/orders/checkout/", {
            "name": "Guest Customer", "email": "guest@example.test", "phone_number": "0712 345 678",
            "county": "Kiambu", "town": "Ruiru", "estate": "Green Estate", "payment_method": "cash_on_delivery",
        }, format="json")
        self.assertEqual(checkout.status_code, 201, checkout.data)
        order = Order.objects.get(pk=checkout.data["id"])
        self.assertIsNone(order.customer_id)
        self.assertEqual(order.guest_name, "Guest Customer")
        self.assertEqual(order.address_snapshot["town"], "Ruiru")
        tracked = self.client.post("/api/orders/track/", {
            "order_reference": order.order_number, "phone_number": "+254 712 345 678",
        }, format="json")
        self.assertEqual(tracked.status_code, 200, tracked.data)
        self.assertEqual(tracked.data["order_number"], order.order_number)
        denied = self.client.post("/api/orders/track/", {
            "order_reference": order.order_number, "phone_number": "0711111111",
        }, format="json")
        self.assertEqual(denied.status_code, 404)
