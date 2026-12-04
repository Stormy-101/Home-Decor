from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework.routers import DefaultRouter
from categories.views import CategoryViewSet
from products.views import CurrentHeroCampaignView, ProductViewSet
from accounts.views import AddressDetailView, AddressListCreateView, CustomerProfileView, RegistrationView
from cart.views import CartItemCreateView, CartItemDetailView, CartView
from orders.views import (AdminOrderDetailView, AdminOrderFulfilmentView, AdminOrderListView,
                          CheckoutView, CustomerOrderDetailView, CustomerOrderListView, DeliveryZoneViewSet, TrackOrderView)
from payments.views import (DarajaCallbackView, InitializePaystackView, InitiateMpesaPaymentView,
                            MpesaPaymentStatusView, PaystackWebhookView, VerifyPaystackView)


def health_check(request):
    return JsonResponse({"status": "ok", "service": "house-decor-api"})


router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("categories", CategoryViewSet, basename="category")
router.register("delivery-zones", DeliveryZoneViewSet, basename="delivery-zone")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/campaigns/current/", CurrentHeroCampaignView.as_view(), name="current-hero-campaign"),
    path("api/assistant/", include("assistant.urls")),
    path("api/token/", TokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("api/accounts/register/", RegistrationView.as_view(), name="customer-register"),
    path("api/accounts/me/", CustomerProfileView.as_view(), name="customer-profile"),
    path("api/addresses/", AddressListCreateView.as_view(), name="address-list-create"),
    path("api/addresses/<int:pk>/", AddressDetailView.as_view(), name="address-detail"),
    path("api/cart/", CartView.as_view(), name="cart-detail"),
    path("api/cart/items/", CartItemCreateView.as_view(), name="cart-item-create"),
    path("api/cart/items/<int:pk>/", CartItemDetailView.as_view(), name="cart-item-detail"),
    path("api/orders/checkout/", CheckoutView.as_view(), name="order-checkout"),
    path("api/orders/track/", TrackOrderView.as_view(), name="order-track"),
    path("api/orders/", CustomerOrderListView.as_view(), name="customer-order-list"),
    path("api/orders/<int:pk>/", CustomerOrderDetailView.as_view(), name="customer-order-detail"),
    path("api/admin/orders/", AdminOrderListView.as_view(), name="admin-order-list"),
    path("api/admin/orders/<int:pk>/", AdminOrderDetailView.as_view(), name="admin-order-detail"),
    path("api/admin/orders/<int:pk>/fulfilment/", AdminOrderFulfilmentView.as_view(), name="admin-order-fulfilment"),
    path("api/payments/orders/<int:order_id>/stk-push/", InitiateMpesaPaymentView.as_view(), name="mpesa-stk-push"),
    path("api/payments/orders/<int:order_id>/status/", MpesaPaymentStatusView.as_view(), name="mpesa-payment-status"),
    path("api/payments/paystack/orders/<int:order_id>/initialize/", InitializePaystackView.as_view(), name="paystack-initialize"),
    path("api/payments/paystack/orders/<int:order_id>/verify/", VerifyPaystackView.as_view(), name="paystack-verify"),
    path("api/payments/paystack/webhook/", PaystackWebhookView.as_view(), name="paystack-webhook"),
    path("api/payments/daraja/callback/<str:callback_token>/", DarajaCallbackView.as_view(), name="daraja-stk-callback"),
] + [path("api/", include(router.urls))] + (static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT) if settings.DEBUG else [])
