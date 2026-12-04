from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Conversation, Message
from .serializers import ConversationDetailSerializer, ConversationSerializer, SendMessageSerializer
from .services import DecorAIServiceError, generate_reply
from config.guest import GuestAssistantThrottle, guest_token


def owned_conversations(request):
    return (Conversation.objects.filter(user=request.user) if request.user.is_authenticated
            else Conversation.objects.filter(guest_token=guest_token(request)))


class ConversationListCreateView(generics.ListCreateAPIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestAssistantThrottle,)
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return owned_conversations(self.request)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user if self.request.user.is_authenticated else None,
                        guest_token=None if self.request.user.is_authenticated else guest_token(self.request))


class ConversationDetailView(generics.RetrieveAPIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestAssistantThrottle,)
    serializer_class = ConversationDetailSerializer
    lookup_field = "id"
    lookup_url_kwarg = "conversation_id"

    def get_queryset(self):
        return owned_conversations(self.request).prefetch_related("messages")


class ConversationMessageView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestAssistantThrottle,)

    def post(self, request, conversation_id):
        conversation = get_object_or_404(owned_conversations(request), id=conversation_id)
        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content = serializer.validated_data["content"]
        client_message_id = serializer.validated_data.get("client_message_id")
        if client_message_id:
            user_message, created = Message.objects.get_or_create(
                conversation=conversation,
                client_message_id=client_message_id,
                defaults={"role": Message.Role.USER, "content": content},
            )
            if not created and (user_message.role != Message.Role.USER or user_message.content != content):
                return Response({"detail": "This message ID was already used for different content."}, status=status.HTTP_409_CONFLICT)
            if not created:
                existing_reply = getattr(user_message, "assistant_reply", None)
                if existing_reply is not None:
                    return Response({"user_message": user_message.id, "message": {
                        "id": existing_reply.id, "role": existing_reply.role,
                        "content": existing_reply.content, "created_at": existing_reply.created_at,
                    }}, status=status.HTTP_200_OK)
        else:
            user_message = Message.objects.create(
                conversation=conversation, role=Message.Role.USER, content=content
            )
        if conversation.title == "New conversation":
            conversation.title = user_message.content[:117] + ("..." if len(user_message.content) > 120 else "")
            conversation.save(update_fields=("title", "updated_at"))
        try:
            history = list(conversation.messages.order_by("created_at", "id").all())
            reply = generate_reply(history[-24:])
        except DecorAIServiceError as exc:
            return Response({"detail": exc.public_message}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        assistant_message, _ = Message.objects.get_or_create(
            reply_to=user_message,
            defaults={"conversation": conversation, "role": Message.Role.ASSISTANT, "content": reply},
        )
        conversation.save(update_fields=("updated_at",))
        return Response({"user_message": user_message.id, "message": {
            "id": assistant_message.id, "role": assistant_message.role,
            "content": assistant_message.content, "created_at": assistant_message.created_at,
        }}, status=status.HTTP_201_CREATED)
