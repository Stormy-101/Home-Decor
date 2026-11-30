from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from io import BytesIO
import json
from PIL import Image as PillowImage
from rest_framework.test import APITestCase
from categories.models import Category
from .models import Product


class ProductApiTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="product-admin", email="product-admin@example.invalid", password="test-password-42"
        )
        self.category = Category.objects.create(name="API test category")

    def test_public_reads_and_admin_product_crud(self):
        denied = self.client.post("/api/products/", {
            "name": "Unauthorised", "price": "10.00", "category": self.category.pk
        }, format="json")
        self.assertIn(denied.status_code, (401, 403))

        self.client.force_authenticate(user=self.admin)
        created = self.client.post("/api/products/", {
            "name": "API test vase", "description": "A test item", "price": "1250.50",
            "category": self.category.pk, "is_active": True,
            "variants": [{"colour": "Olive", "sku": "API-TEST-OLIVE", "stock_quantity": 4, "is_available": True}],
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        product_id = created.data["id"]

        public_client = self.client_class()
        public_list = public_client.get("/api/products/")
        self.assertEqual(public_list.status_code, 200)
        self.assertTrue(any(item["id"] == product_id for item in public_list.data))
        public_categories = public_client.get("/api/categories/")
        self.assertTrue(any(item["id"] == self.category.pk for item in public_categories.data))

        updated = self.client.patch(f"/api/products/{product_id}/", {
            "name": "API test vase edited",
            "variants": [{"id": created.data["variants"][0]["id"], "colour": "Natural", "sku": "API-TEST-OLIVE", "stock_quantity": 7, "is_available": True}],
        }, format="json")
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["variants"][0]["stock_quantity"], 7)
        self.assertEqual(updated.data["variants"][0]["sku"], "API-TEST-OLIVE")

        self.assertEqual(self.client.delete(f"/api/products/{product_id}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/products/{product_id}/").status_code, 404)

    def test_multiple_image_uploads(self):
        uploads = []
        for name in ("first.png", "second.png"):
            buffer = BytesIO()
            PillowImage.new("RGB", (2, 2), "#827765").save(buffer, format="PNG")
            uploads.append(SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png"))
        self.client.force_authenticate(user=self.admin)
        response = self.client.post("/api/products/", {
            "name": "API image upload", "price": "25.00", "category": self.category.pk,
            "uploads": uploads,
            "variants": json.dumps([{"colour": "Sand", "sku": "API-IMAGE-SAND", "stock_quantity": 2, "is_available": True}]),
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(len(response.data["images"]), 2)
        self.assertEqual(response.data["variants"][0]["stock_quantity"], 2)

    def test_inactive_products_are_hidden_from_public(self):
        product = Product.objects.create(
            name="Hidden test product", price="1.00", category=self.category, is_active=False
        )
        response = self.client.get(f"/api/products/{product.pk}/")
        self.assertEqual(response.status_code, 404)
