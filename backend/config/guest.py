import uuid

from rest_framework.exceptions import ValidationError
from rest_framework.throttling import AnonRateThrottle


class GuestCartThrottle(AnonRateThrottle):
    scope = "guest_cart"


class GuestAssistantThrottle(AnonRateThrottle):
    scope = "guest_assistant"


class GuestCheckoutThrottle(AnonRateThrottle):
    scope = "guest_checkout"


def guest_token(request):
    value = request.headers.get("X-Guest-Token", "")
    try:
        return str(uuid.UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError({"guest_session": "A valid guest session is required."})
