"""Server-to-server Paystack calls. This integration intentionally permits test keys only."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


API_BASE = "https://api.paystack.co"


class PaystackError(Exception):
    pass


def _secret_key():
    key = settings.PAYSTACK_SECRET_KEY.strip()
    if not key.startswith("sk_test_"):
        raise PaystackError("Paystack test credentials are not configured.")
    return key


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
    return result.get("data")


def initialize_transaction(*, email, amount_minor, reference, callback_url, order_number):
    return _request("/transaction/initialize", method="POST", payload={
        "email": email,
        "amount": amount_minor,
        "currency": settings.PAYSTACK_CURRENCY,
        "reference": reference,
        "callback_url": callback_url,
        "channels": ["card"],
        "metadata": {"order_number": order_number},
    })


def verify_transaction(reference):
    from urllib.parse import quote
    return _request(f"/transaction/verify/{quote(reference, safe='')}")
