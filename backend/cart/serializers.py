from rest_framework import serializers
from .models import Cart, CartItem


class CartItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="variant.product_id", read_only=True)
    product_name = serializers.CharField(source="variant.product.name", read_only=True)
    variant_colour = serializers.CharField(source="variant.colour", read_only=True)
    sku = serializers.CharField(source="variant.sku", read_only=True)
    unit_price = serializers.DecimalField(source="variant.product.price", max_digits=12, decimal_places=2, read_only=True)
    image = serializers.SerializerMethodField()
    line_subtotal = serializers.SerializerMethodField()
    available_stock = serializers.IntegerField(source="variant.stock_quantity", read_only=True)

    class Meta:
        model = CartItem
        fields = ("id", "product_id", "product_name", "variant", "variant_colour", "sku", "quantity",
                  "unit_price", "line_subtotal", "available_stock", "image")
        read_only_fields = fields

    def get_image(self, item):
        image = item.variant.product.images.first()
        if not image:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(image.image.url) if request else image.image.url

    def get_line_subtotal(self, item):
        return item.variant.product.price * item.quantity


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("id", "items", "subtotal", "updated_at")

    def get_subtotal(self, cart):
        return sum((item.variant.product.price * item.quantity for item in cart.items.all()), start=0)
