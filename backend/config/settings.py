from pathlib import Path
import os
from datetime import timedelta
from dotenv import load_dotenv
from corsheaders.defaults import default_headers

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
DEBUG = os.getenv("DJANGO_DEBUG", "False").lower() in {"true", "1", "yes"}
ALLOWED_HOSTS = [host.strip() for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if host.strip()]

INSTALLED_APPS = [
    "unfold", "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "corsheaders", "accounts", "products", "categories", "assistant",
    "inventory", "cart", "orders", "payments",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware", "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request", "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages"]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql", "NAME": os.getenv("POSTGRES_DB", "house_decor"),
    "USER": os.getenv("POSTGRES_USER", "postgres"), "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
    "HOST": os.getenv("POSTGRES_HOST", "localhost"), "PORT": os.getenv("POSTGRES_PORT", "5432"),
}}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("rest_framework_simplejwt.authentication.JWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.AllowAny",),
    "DEFAULT_THROTTLE_RATES": {"order_track": "10/hour", "guest_cart": "300/hour", "guest_assistant": "20/hour", "guest_checkout": "10/hour", "paystack": "30/hour"},
}
SIMPLE_JWT = {"ACCESS_TOKEN_LIFETIME": timedelta(minutes=30), "REFRESH_TOKEN_LIFETIME": timedelta(days=1)}
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in os.getenv("DJANGO_CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",") if origin.strip()]
if DEBUG:
    # Vite's local URL may use either hostname and port; keep each dev origin explicit.
    CORS_ALLOWED_ORIGINS = list(dict.fromkeys((
        *CORS_ALLOWED_ORIGINS,
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174",
    )))
CORS_ALLOW_HEADERS = (*default_headers, "x-guest-token")
MPESA_CONSUMER_KEY = os.getenv("MPESA_CONSUMER_KEY", "")
MPESA_CONSUMER_SECRET = os.getenv("MPESA_CONSUMER_SECRET", "")
MPESA_BUSINESS_SHORTCODE = os.getenv("MPESA_BUSINESS_SHORTCODE", "")
MPESA_PASSKEY = os.getenv("MPESA_PASSKEY", "")
MPESA_CALLBACK_URL = os.getenv("MPESA_CALLBACK_URL", "")
MPESA_CALLBACK_TOKEN = os.getenv("MPESA_CALLBACK_TOKEN", "")
MPESA_ENVIRONMENT = os.getenv("MPESA_ENVIRONMENT", "sandbox")
MPESA_HTTP_TIMEOUT = float(os.getenv("MPESA_HTTP_TIMEOUT", "15"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
DECOR_AI_MODEL = os.getenv("DECOR_AI_MODEL", "gpt-4o-mini")
DECOR_AI_TIMEOUT = float(os.getenv("DECOR_AI_TIMEOUT", "25"))
PAYSTACK_SECRET_KEY = os.getenv("PAYSTACK_SECRET_KEY", "")
PAYSTACK_WEBHOOK_SECRET_TEST = os.getenv("PAYSTACK_WEBHOOK_SECRET_TEST", "")
PAYSTACK_WEBHOOK_SECRET_LIVE = os.getenv("PAYSTACK_WEBHOOK_SECRET_LIVE", "")
PAYSTACK_WEBHOOK_LEGACY = os.getenv("PAYSTACK_WEBHOOK_LEGACY", "false").lower() == "true"
PAYSTACK_CALLBACK_URL = os.getenv("PAYSTACK_CALLBACK_URL", "")
PAYSTACK_PUBLIC_KEY = os.getenv("PAYSTACK_PUBLIC_KEY", "")
PAYSTACK_WEBHOOK_URL = os.getenv("PAYSTACK_WEBHOOK_URL", "")
PAYSTACK_CURRENCY = "KES"
PAYSTACK_HTTP_TIMEOUT = float(os.getenv("PAYSTACK_HTTP_TIMEOUT", "20"))

from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

UNFOLD = {
    "SITE_TITLE": "Verdant Decor Admin",
    "SITE_HEADER": "Verdant Decor",
    "SITE_SUBHEADER": "Commerce Studio",
    "SITE_URL": "/",
    "SITE_SYMBOL": "chair",
    "DASHBOARD_CALLBACK": "config.dashboard.dashboard_callback",
    "THEME": "light",
    "BORDER_RADIUS": "12px",
    "COLORS": {
        "base": {
            "50": "#fcfaf7", "100": "#f7f3ed", "200": "#eee7dc", "300": "#dfd5c7",
            "400": "#b9ac9b", "500": "#8b7e6e", "600": "#6e6255", "700": "#564c43",
            "800": "#3d3731", "900": "#292622", "950": "#191714",
        },
        "primary": {
            "50": "#faf2ed", "100": "#f4e4d9", "200": "#eac9b5", "300": "#dbaa8c",
            "400": "#c68a69", "500": "#aa7054", "600": "#8e5942", "700": "#714636",
            "800": "#56362c", "900": "#3e2821", "950": "#251711",
        },
        "font": {
            "subtle-light": "#8b7e6e", "subtle-dark": "#b9ac9b",
            "default-light": "#6e6255", "default-dark": "#dfd5c7",
            "important-light": "#292622", "important-dark": "#fcfaf7",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {"title": _("Dashboard"), "separator": False, "collapsible": False, "items": [
                {"title": _("Overview"), "icon": "space_dashboard", "link": reverse_lazy("admin:index")},
            ]},
            {"title": _("Products"), "separator": True, "collapsible": True, "items": [
                {"title": _("Products"), "icon": "chair", "link": reverse_lazy("admin:products_product_changelist")},
                {"title": _("Product imagery"), "icon": "image", "link": reverse_lazy("admin:products_productimage_changelist")},
                {"title": _("Hero campaigns"), "icon": "campaign", "link": reverse_lazy("admin:products_herocampaign_changelist")},
            ]},
            {"title": _("Categories"), "separator": True, "collapsible": True, "items": [
                {"title": _("Categories"), "icon": "category", "link": reverse_lazy("admin:categories_category_changelist")},
            ]},
            {"title": _("Inventory"), "separator": True, "collapsible": True, "items": [
                {"title": _("Product variants & stock"), "icon": "inventory_2", "link": reverse_lazy("admin:products_productvariant_changelist")},
            ]},
            {"title": _("Orders"), "separator": True, "collapsible": True, "items": [
                {"title": _("Orders"), "icon": "receipt_long", "link": reverse_lazy("admin:orders_order_changelist")},
                {"title": _("Order items"), "icon": "list_alt", "link": reverse_lazy("admin:orders_orderitem_changelist")},
                {"title": _("Delivery zones"), "icon": "local_shipping", "link": reverse_lazy("admin:orders_deliveryzone_changelist")},
                {"title": _("Shopping carts"), "icon": "shopping_cart", "link": reverse_lazy("admin:cart_cart_changelist")},
                {"title": _("Cart items"), "icon": "add_shopping_cart", "link": reverse_lazy("admin:cart_cartitem_changelist")},
            ]},
            {"title": _("Payments"), "separator": True, "collapsible": True, "items": [
                {"title": _("Payment attempts"), "icon": "payments", "link": reverse_lazy("admin:payments_paymentattempt_changelist")},
            ]},
            {"title": _("Customers"), "separator": True, "collapsible": True, "items": [
                {"title": _("Customer profiles"), "icon": "person", "link": reverse_lazy("admin:accounts_customerprofile_changelist")},
                {"title": _("Delivery addresses"), "icon": "location_on", "link": reverse_lazy("admin:accounts_deliveryaddress_changelist")},
            ]},
            {"title": _("Accounts"), "separator": True, "collapsible": True, "items": [
                {"title": _("Users"), "icon": "group", "link": reverse_lazy("admin:auth_user_changelist")},
                {"title": _("Groups & permissions"), "icon": "admin_panel_settings", "link": reverse_lazy("admin:auth_group_changelist")},
            ]},
        ],
    },
}
