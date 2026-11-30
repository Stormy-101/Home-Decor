import base64
import json
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone


class DarajaError(Exception):
    def __init__(self, message, *, outcome_unknown=False, definitive=False):
        super().__init__(message)
        self.outcome_unknown = outcome_unknown
        self.definitive = definitive


def normalize_phone_number(value):
    import re

    phone = re.sub(r"[\s()+-]", "", str(value or ""))
    if phone.startswith("0") and len(phone) == 10 and phone[1] in "17":
        phone = "254" + phone[1:]
    elif phone.startswith("+254"):
        phone = phone[1:]
    if not re.fullmatch(r"254[17]\d{8}", phone):
        raise ValueError("Enter a Kenyan M-Pesa number such as 0712345678 or 254712345678.")
    return phone


def _base_url():
    environment = settings.MPESA_ENVIRONMENT.lower()
    if environment == "sandbox":
        return "https://sandbox.safaricom.co.ke"
    if environment in ("production", "prod"):
        return "https://api.safaricom.co.ke"
    raise DarajaError("M-Pesa environment must be sandbox or production.", definitive=True)


def _validate_configuration():
    required = (settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET,
                settings.MPESA_BUSINESS_SHORTCODE, settings.MPESA_PASSKEY,
                settings.MPESA_CALLBACK_URL, settings.MPESA_CALLBACK_TOKEN)
    if not all(required):
        raise DarajaError("M-Pesa is not configured. Contact the shop administrator.", definitive=True)
    if not settings.MPESA_CALLBACK_URL.startswith("https://"):
        raise DarajaError("The M-Pesa callback URL must use HTTPS.", definitive=True)
    _base_url()


def _request_json(url, *, method="GET", payload=None, headers=None, outcome_unknown=False):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request_headers = {"Accept": "application/json", **(headers or {})}
    if data is not None:
        request_headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=settings.MPESA_HTTP_TIMEOUT) as response:
            body = response.read()
    except HTTPError as exc:
        # The provider explicitly rejected this request, so it is safe to retry after correction.
        try:
            detail = json.loads(exc.read().decode("utf-8"))
            message = detail.get("errorMessage") or detail.get("ResponseDescription") or "Safaricom rejected the request."
        except (ValueError, AttributeError):
            message = "Safaricom rejected the request."
        raise DarajaError(str(message)[:300], definitive=True) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise DarajaError("Safaricom could not be reached. The request result may be unknown.",
                          outcome_unknown=outcome_unknown) from exc
    try:
        result = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise DarajaError("Safaricom returned an unreadable response.", outcome_unknown=outcome_unknown) from exc
    if not isinstance(result, dict):
        raise DarajaError("Safaricom returned an invalid response.", outcome_unknown=outcome_unknown)
    return result


def get_access_token():
    _validate_configuration()
    cache_key = f"daraja_access_token_{settings.MPESA_ENVIRONMENT.lower()}"
    token = cache.get(cache_key)
    if token:
        return token
    credentials = f"{settings.MPESA_CONSUMER_KEY}:{settings.MPESA_CONSUMER_SECRET}".encode("utf-8")
    authorization = base64.b64encode(credentials).decode("ascii")
    response = _request_json(
        f"{_base_url()}/oauth/v1/generate?grant_type=client_credentials",
        headers={"Authorization": f"Basic {authorization}"},
    )
    token = response.get("access_token")
    if not token:
        raise DarajaError("Safaricom did not return an access token.")
    try:
        ttl = max(int(response.get("expires_in", 3600)) - 60, 30)
    except (TypeError, ValueError):
        ttl = 3300
    cache.set(cache_key, token, ttl)
    return token


def _timestamp_and_password():
    timestamp = timezone.now().astimezone(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")
    raw_password = f"{settings.MPESA_BUSINESS_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}".encode("utf-8")
    password = base64.b64encode(raw_password).decode("ascii")
    return timestamp, password


def _post_api(path, payload, *, unknown=False):
    token = get_access_token()
    return _request_json(f"{_base_url()}{path}", method="POST", payload=payload,
                         headers={"Authorization": f"Bearer {token}"}, outcome_unknown=unknown)


def callback_url():
    base = settings.MPESA_CALLBACK_URL.rstrip("/")
    token = quote(settings.MPESA_CALLBACK_TOKEN, safe="")
    return f"{base}/{token}/"


def initiate_stk_push(attempt):
    _validate_configuration()
    if attempt.amount != attempt.amount.to_integral_value():
        raise DarajaError("M-Pesa STK Push accepts whole KES amounts only.", definitive=True)
    if attempt.amount < 1:
        raise DarajaError("The order total must be at least KES 1 to pay by M-Pesa.", definitive=True)
    timestamp, password = _timestamp_and_password()
    shortcode = settings.MPESA_BUSINESS_SHORTCODE
    payload = {
        "BusinessShortCode": shortcode,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": int(attempt.amount),
        "PartyA": attempt.phone_number,
        "PartyB": shortcode,
        "PhoneNumber": attempt.phone_number,
        "CallBackURL": callback_url(),
        "AccountReference": attempt.order.order_number.replace("-", "")[-12:],
        "TransactionDesc": f"Order {attempt.order.order_number[-8:]}",
    }
    response = _post_api("/mpesa/stkpush/v1/processrequest", payload, unknown=True)
    if str(response.get("ResponseCode")) != "0" or not response.get("CheckoutRequestID"):
        message = response.get("ResponseDescription") or response.get("errorMessage") or "Safaricom did not accept the STK request."
        raise DarajaError(str(message)[:300], definitive=True)
    return response


def query_stk_push(attempt):
    _validate_configuration()
    if not attempt.checkout_request_id:
        raise DarajaError("This payment attempt has no Safaricom checkout request ID.", definitive=True)
    timestamp, password = _timestamp_and_password()
    payload = {"BusinessShortCode": settings.MPESA_BUSINESS_SHORTCODE, "Password": password,
               "Timestamp": timestamp, "CheckoutRequestID": attempt.checkout_request_id}
    return _post_api("/mpesa/stkpushquery/v1/query", payload)


def parse_transaction_date(value):
    try:
        parsed = datetime.strptime(str(value), "%Y%m%d%H%M%S")
        return parsed.replace(tzinfo=ZoneInfo("Africa/Nairobi"))
    except (TypeError, ValueError):
        return None
