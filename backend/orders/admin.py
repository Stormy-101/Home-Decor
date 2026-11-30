from django.contrib import admin
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline
from .models import DeliveryZone, Order, OrderItem


@admin.register(DeliveryZone)
class DeliveryZoneAdmin(ModelAdmin):
    list_display = ("county", "town", "fee", "is_active", "updated_at")
    list_filter = ("is_active", "county")
    search_fields = ("county", "town")
    readonly_fields = ("updated_at",)
    list_per_page = 25


class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_name", "colour", "sku", "quantity", "unit_price", "subtotal")
    can_delete = False


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = ("order_number", "customer", "grand_total", "payment_status_badge", "fulfilment_status_badge", "created_at")
    list_filter = ("payment_status", "fulfilment_status", "created_at")
    search_fields = ("order_number", "customer__email", "customer__customer_profile__full_name")
    readonly_fields = ("order_number", "customer", "address_snapshot", "payment_method", "subtotal", "delivery_fee",
                       "discount", "grand_total", "payment_status", "created_at", "updated_at")
    inlines = (OrderItemInline,)
    list_per_page = 25

    @admin.display(description="Payment", ordering="payment_status")
    def payment_status_badge(self, obj):
        color = "#47785b" if obj.payment_status == Order.PaymentStatus.PAID else "#aa7054" if obj.payment_status == Order.PaymentStatus.PENDING else "#9a493d"
        return format_html('<span style="color:{};font-weight:600">{}</span>', color, obj.get_payment_status_display())

    @admin.display(description="Fulfilment", ordering="fulfilment_status")
    def fulfilment_status_badge(self, obj):
        color = "#47785b" if obj.fulfilment_status == Order.FulfilmentStatus.DELIVERED else "#aa7054" if obj.fulfilment_status in (Order.FulfilmentStatus.PENDING, Order.FulfilmentStatus.PROCESSING) else "#6e6255"
        return format_html('<span style="color:{};font-weight:600">{}</span>', color, obj.get_fulfilment_status_display())


@admin.register(OrderItem)
class OrderItemAdmin(ModelAdmin):
    list_display = ("order", "product_name", "colour", "sku", "quantity", "unit_price", "subtotal")
    search_fields = ("order__order_number", "product_name", "sku")
    list_per_page = 25
