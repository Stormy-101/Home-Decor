import uuid
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from openai import OpenAIError, RateLimitError
from rest_framework.test import APITestCase

from categories.models import Category
from products.models import Product, ProductVariant
from .catalogue_tools import get_product, list_categories, search_products
from .models import Conversation, Message
from .services import DecorAIServiceError, generate_reply


class DecorAIConversationTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username="decor-a", password="pass12345")
        self.other = user_model.objects.create_user(username="decor-b", password="pass12345")

    @patch("assistant.views.generate_reply", return_value="Hello guest.")
    def test_guest_conversations_are_session_scoped(self, generate):
        guest = str(uuid.uuid4())
        other = str(uuid.uuid4())
        self.client.credentials(HTTP_X_GUEST_TOKEN=guest)
        created = self.client.post("/api/assistant/conversations/", {}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        sent = self.client.post(f"/api/assistant/conversations/{created.data['id']}/messages/", {"content": "Hello"}, format="json")
        self.assertEqual(sent.status_code, 201, sent.data)
        self.assertEqual(self.client.get(f"/api/assistant/conversations/{created.data['id']}/").status_code, 200)
        self.client.credentials(HTTP_X_GUEST_TOKEN=other)
        self.assertEqual(self.client.get(f"/api/assistant/conversations/{created.data['id']}/").status_code, 404)

    @patch("assistant.views.generate_reply", return_value="The vase costs KES 1250.00.")
    def test_create_send_and_retrieve_conversation(self, generate):
        self.client.force_authenticate(self.user)
        created = self.client.post("/api/assistant/conversations/", {}, format="json")
        self.assertEqual(created.status_code, 201)
        conversation_id = created.data["id"]

        sent = self.client.post(f"/api/assistant/conversations/{conversation_id}/messages/", {
            "content": "How much is the vase?",
        }, format="json")
        self.assertEqual(sent.status_code, 201, sent.data)
        self.assertEqual(sent.data["message"]["content"], "The vase costs KES 1250.00.")
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(Message.objects.filter(conversation_id=conversation_id).count(), 2)

        history = self.client.get(f"/api/assistant/conversations/{conversation_id}/")
        self.assertEqual([message["role"] for message in history.data["messages"]], ["user", "assistant"])
        self.assertEqual(history.data["title"], "How much is the vase?")

    def test_users_cannot_access_other_users_conversations(self):
        conversation = Conversation.objects.create(user=self.user)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/assistant/conversations/{conversation.id}/").status_code, 404)
        response = self.client.post(f"/api/assistant/conversations/{conversation.id}/messages/", {
            "content": "See another user's history",
        }, format="json")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(conversation.messages.count(), 0)

    @patch("assistant.views.generate_reply", side_effect=DecorAIServiceError("secret provider detail"))
    def test_ai_error_is_sanitized_and_user_message_is_retained(self, _generate):
        self.client.force_authenticate(self.user)
        conversation = Conversation.objects.create(user=self.user)
        response = self.client.post(f"/api/assistant/conversations/{conversation.id}/messages/", {
            "content": "Find a lamp",
        }, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret provider detail", str(response.data))
        self.assertEqual(conversation.messages.count(), 1)

    def test_message_validation(self):
        self.client.force_authenticate(self.user)
        conversation = Conversation.objects.create(user=self.user)
        for content in ("  ", "x" * 4001):
            response = self.client.post(f"/api/assistant/conversations/{conversation.id}/messages/", {"content": content}, format="json")
            self.assertEqual(response.status_code, 400)
        self.assertEqual(conversation.messages.count(), 0)

    @patch("assistant.views.generate_reply", side_effect=[DecorAIServiceError("provider detail"), "A saved reply."])
    def test_retry_after_provider_error_reuses_the_user_message(self, generate):
        self.client.force_authenticate(self.user)
        conversation = Conversation.objects.create(user=self.user)
        client_message_id = str(uuid.uuid4())
        payload = {"content": "Find me a vase", "client_message_id": client_message_id}
        url = f"/api/assistant/conversations/{conversation.id}/messages/"

        failed = self.client.post(url, payload, format="json")
        self.assertEqual(failed.status_code, 503)
        self.assertEqual(failed.data["detail"], "Decor AI is temporarily unavailable. Please try again shortly.")
        self.assertEqual(conversation.messages.filter(role=Message.Role.USER).count(), 1)

        retried = self.client.post(url, payload, format="json")
        self.assertEqual(retried.status_code, 201, retried.data)
        self.assertEqual(conversation.messages.filter(role=Message.Role.USER).count(), 1)
        self.assertEqual(conversation.messages.filter(role=Message.Role.ASSISTANT).count(), 1)
        self.assertEqual(generate.call_count, 2)

    @patch("assistant.views.generate_reply", return_value="A saved reply.")
    def test_repeating_a_completed_request_returns_existing_reply(self, generate):
        self.client.force_authenticate(self.user)
        conversation = Conversation.objects.create(user=self.user)
        payload = {"content": "Find me a vase", "client_message_id": str(uuid.uuid4())}
        url = f"/api/assistant/conversations/{conversation.id}/messages/"

        first = self.client.post(url, payload, format="json")
        repeated = self.client.post(url, payload, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(first.data["message"]["id"], repeated.data["message"]["id"])
        self.assertEqual(conversation.messages.count(), 2)
        self.assertEqual(generate.call_count, 1)

        conflict = self.client.post(url, {**payload, "content": "Different text"}, format="json")
        self.assertEqual(conflict.status_code, 409)


class DecorAICatalogueToolTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Ceramics")
        self.product = Product.objects.create(name="Clay vase", description="Hand finished stoneware", price="1250.00", category=self.category)
        ProductVariant.objects.create(product=self.product, colour="Sand", sku="DECOR-AI-SAND", stock_quantity=3)
        self.hidden = Product.objects.create(name="Hidden bowl", description="Not for sale", price="100.00", category=self.category, is_active=False)

    def test_read_tools_return_actual_catalogue_values_and_hide_inactive_records(self):
        result = search_products("vase")
        self.assertEqual(result["products"][0]["id"], self.product.id)
        self.assertEqual(result["products"][0]["price"], "1250.00")
        self.assertEqual(result["products"][0]["description"], "Hand finished stoneware")
        self.assertTrue(result["products"][0]["available"])
        self.assertEqual(get_product(self.hidden.id), {"error": "No active catalogue product has that ID."})
        self.assertEqual(list_categories()["categories"][0]["active_product_count"], 1)

    @override_settings(OPENAI_API_KEY="")
    def test_missing_api_key_returns_safe_service_error(self):
        with self.assertRaises(DecorAIServiceError):
            generate_reply([])

    @override_settings(OPENAI_API_KEY="test-key", DECOR_AI_MODEL="test-model", DECOR_AI_TIMEOUT=1)
    @patch("assistant.services.OpenAI")
    def test_provider_errors_are_translated_to_safe_service_error(self, openai_client):
        openai_client.return_value.chat.completions.create.side_effect = OpenAIError("sensitive upstream response")
        with self.assertRaises(DecorAIServiceError) as error:
            generate_reply([])
        self.assertNotIn("sensitive upstream response", str(error.exception))

    @override_settings(OPENAI_API_KEY="test-key", DECOR_AI_MODEL="test-model", DECOR_AI_TIMEOUT=1)
    @patch("assistant.services.OpenAI")
    def test_unexpected_provider_errors_are_also_sanitized(self, openai_client):
        openai_client.return_value.chat.completions.create.side_effect = RuntimeError("sensitive parser detail")
        with self.assertRaises(DecorAIServiceError) as error:
            generate_reply([])
        self.assertNotIn("sensitive parser detail", str(error.exception))

    @override_settings(OPENAI_API_KEY="test-key", DECOR_AI_MODEL="test-model", DECOR_AI_TIMEOUT=1)
    @patch("assistant.services.OpenAI")
    def test_rate_limit_metadata_gets_safe_retry_message(self, openai_client):
        response = SimpleNamespace(
            status_code=429, headers={}, request=SimpleNamespace(headers={}), history=[], next_request=None,
        )
        provider_error = RateLimitError(
            "sensitive provider detail", response=response,
            body={"error": {"code": "rate_limit_exceeded", "type": "rate_limit_error"}},
        )
        openai_client.return_value.chat.completions.create.side_effect = provider_error
        with self.assertRaises(DecorAIServiceError) as error:
            generate_reply([])
        self.assertEqual(error.exception.public_message, "Decor AI is busy right now. Your message is saved; please try again shortly.")
        self.assertNotIn("sensitive provider detail", error.exception.public_message)
        self.assertEqual(openai_client.return_value.chat.completions.create.call_count, 1)

    @override_settings(OPENAI_API_KEY="test-key", DECOR_AI_MODEL="test-model", DECOR_AI_TIMEOUT=1)
    @patch("assistant.services.OpenAI")
    def test_insufficient_quota_metadata_is_not_misreported_as_transient_rate_limit(self, openai_client):
        response = SimpleNamespace(
            status_code=429, headers={}, request=SimpleNamespace(headers={}), history=[], next_request=None,
        )
        provider_error = RateLimitError(
            "sensitive provider detail", response=response,
            body={"error": {"code": "insufficient_quota", "type": "insufficient_quota"}},
        )
        openai_client.return_value.chat.completions.create.side_effect = provider_error
        with self.assertRaises(DecorAIServiceError) as error:
            generate_reply([])
        self.assertEqual(error.exception.public_message, "Decor AI is temporarily unavailable. Please try again later.")
