from django.urls import path

from .views import ConversationDetailView, ConversationListCreateView, ConversationMessageView

urlpatterns = [
    path("conversations/", ConversationListCreateView.as_view(), name="decor-ai-conversations"),
    path("conversations/<uuid:conversation_id>/", ConversationDetailView.as_view(), name="decor-ai-conversation-detail"),
    path("conversations/<uuid:conversation_id>/messages/", ConversationMessageView.as_view(), name="decor-ai-messages"),
]
