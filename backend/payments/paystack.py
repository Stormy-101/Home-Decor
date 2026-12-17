"""Server-to-server Paystack calls."""
import hashlib
import hmac
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


API_BASE = "https://api.paystack.co"


class PaystackError(Exception):
    pass


def _secret_key():
    key = settings.PAYSTACK_SECRET_KEY.strip()
    if not key.startswith(("sk_test_", "sk_live_")):
        raise PaystackError("Paystack credentials are not configured.")
    return key


def webhook_signature_valid(raw, headers):
    """Select the signing mode from server configuration, never from the event."""
    key = _secret_key()
    secret = (settings.PAYSTACK_WEBHOOK_SECRET_LIVE if key.startswith("sk_live_")
              else settings.PAYSTACK_WEBHOOK_SECRET_TEST).strip()
    header = headers.get("Paystack-Signature")
    if not secret and settings.PAYSTACK_WEBHOOK_LEGACY:
        if header is not None:
            return False
        legacy = headers.get("X-Paystack-Signature", "")
        expected = hmac.new(key.encode(), raw, hashlib.sha512).hexdigest()
        return legacy.isascii() and hmac.compare_digest(expected, legacy)

    if not secret.startswith("whsec_") or len(secret) == 6:
        raise PaystackError("Webhook signing secret is not configured.")
    if not header:
        return False

    timestamp = None
    signatures = []
    for field in header.split(","):
        name, _, value = field.strip().partition("=")
        if name == "t":
            if timestamp is not None or not re.fullmatch(r"[0-9]{1,12}", value):
                return False
            timestamp = value
        elif name == "v1":
            key_id, _, signature = value.partition(":")
            if re.fullmatch(r"whk_[^:, ]+", key_id) and re.fullmatch(r"[0-9a-f]{128}", signature):
                signatures.append(signature)
    if timestamp is None or abs(int(time.time()) - int(timestamp)) > 300:
        return False
    message = timestamp.encode("ascii") + b"." + raw
    expected = hmac.new(secret.encode(), message, hashlib.sha512).hexdigest()
    return any(hmac.compare_digest(expected, signature) for signature in signatures)


def _request(path, *, method="GET", payload=None):
    key = _secret_key()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(f"{API_BASE}{path}", data=data, method=method, headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urlopen(request, timeout=settings.PAYSTACK_HTTP_TIMEOUT) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        raise PaystackError("Paystack could not be reached.") from exc
    if not isinstance(result, dict) or result.get("status") is not True:
        raise PaystackError("Paystack did not accept the request.")
    if not isinstance(result.get("data"), dict):
        raise PaystackError("Invalid Paystack response.")
    return result["data"]


def initialize_transaction(*, email, amount_minor, reference, callback_url, order_number):
    return _request("/transaction/initialize", method="POST", payload={
        "email": email,
        "amount": amount_minor,
        "currency": settings.PAYSTACK_CURRENCY,
        "reference": reference,
        "callback_url": callback_url,
        "channels": ["card"],
        "metadata": {"order_number": order_number, "cancel_action": callback_url},
    })


def verify_transaction(reference):
    from urllib.parse import quote
    return _request(f"/transaction/verify/{quote(reference, safe='')}")
