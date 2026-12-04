from rest_framework import serializers
from .models import DeliveryZone, Order, OrderItem


class DeliveryZoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryZone
        fields = ("id", "county", "town", "fee", "is_active", "updated_at")
        read_only_fields = ("id", "updated_at")

    def validate_fee(self, value):
        if value < 0:
            raise serializers.ValidationError("Delivery fee cannot be negative.")
        return value


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ("id", "product", "variant", "product_name", "colour", "sku", "quantity", "unit_price", "subtotal")


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    customer_name = serializers.SerializerMethodField()
    customer_email = serializers.SerializerMethodField()
    customer_phone = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ("id", "order_number", "customer_name", "customer_email", "customer_phone", "address_snapshot",
                  "payment_method", "payment_status", "fulfilment_status", "items", "subtotal", "delivery_fee",
                  "discount", "grand_total", "created_at", "updated_at")

    def get_customer_name(self, order):
        if not order.customer_id:
            return order.guest_name
        profile = getattr(order.customer, "customer_profile", None)
        return profile.full_name if profile else order.customer.get_full_name() or order.customer.username

    def get_customer_phone(self, order):
        if not order.customer_id:
            return order.guest_phone
        profile = getattr(order.customer, "customer_profile", None)
        return profile.phone_number if profile else ""

    def get_customer_email(self, order):
        return order.customer.email if order.customer_id else order.guest_email
