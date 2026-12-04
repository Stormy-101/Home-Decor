import uuid

from django.conf import settings
from django.db import models


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="decor_ai_conversations", null=True, blank=True)
    guest_token = models.UUIDField(null=True, blank=True, db_index=True)
    title = models.CharField(max_length=120, default="New conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)

    def __str__(self):
        return f"{self.title} ({self.user})"


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=12, choices=Role.choices)
    content = models.TextField()
    client_message_id = models.UUIDField(null=True, blank=True, editable=False)
    reply_to = models.OneToOneField(
        "self", null=True, blank=True, related_name="assistant_reply", on_delete=models.CASCADE
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("conversation", "client_message_id"),
                condition=models.Q(client_message_id__isnull=False),
                name="unique_conversation_client_message_id",
            ),
        ]

    def __str__(self):
        return f"{self.role}: {self.content[:60]}"
