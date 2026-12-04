from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from products.models import ProductVariant
from config.guest import GuestCartThrottle, guest_token
from .models import Cart, CartItem
from .serializers import CartItemSerializer, CartSerializer


def get_cart(request):
    identity = {"customer": request.user} if request.user.is_authenticated else {"guest_token": guest_token(request)}
    cart, _ = Cart.objects.get_or_create(**identity)
    return cart


class CartView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestCartThrottle,)

    def get(self, request):
        cart = get_cart(request)
        return Response(CartSerializer(cart, context={"request": request}).data)


class CartItemCreateView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestCartThrottle,)

    @transaction.atomic
    def post(self, request):
        cart = get_cart(request)
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        variant_id = request.data.get("variant_id")
        if variant_id in (None, ""):
            return Response({"variant_id": ["Choose a product variation."]}, status=status.HTTP_400_BAD_REQUEST)
        quantity = request.data.get("quantity", 1)
        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            return Response({"quantity": ["Enter a whole number." ]}, status=status.HTTP_400_BAD_REQUEST)
        if quantity < 1:
            return Response({"quantity": ["Quantity must be at least one."]}, status=status.HTTP_400_BAD_REQUEST)
        variant = get_object_or_404(ProductVariant.objects.select_for_update().select_related("product"), pk=variant_id)
        if not variant.is_available or not variant.product.is_active or not variant.product.category.is_active:
            return Response({"variant_id": ["This product variation is unavailable."]}, status=status.HTTP_400_BAD_REQUEST)
        line = CartItem.objects.select_for_update().filter(cart=cart, variant=variant).first()
        new_quantity = quantity if line is None else line.quantity + quantity
        if new_quantity > variant.stock_quantity:
            return Response({"quantity": [f"Only {variant.stock_quantity} units are currently available."]},
                            status=status.HTTP_400_BAD_REQUEST)
        created = line is None
        if created:
            line = CartItem.objects.create(cart=cart, variant=variant, quantity=new_quantity)
        else:
            line.quantity = new_quantity
            line.save(update_fields=("quantity", "updated_at"))
        return Response(CartItemSerializer(line, context={"request": request}).data,
                        status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class CartItemDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestCartThrottle,)
    serializer_class = CartItemSerializer
    http_method_names = ("get", "patch", "delete", "head", "options")

    def get_queryset(self):
        identity = ({"cart__customer": self.request.user} if self.request.user.is_authenticated
                    else {"cart__guest_token": guest_token(self.request)})
        return CartItem.objects.filter(**identity).select_related("variant__product")

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        line = get_object_or_404(self.get_queryset().select_for_update().select_related("variant"), pk=kwargs["pk"])
        try:
            quantity = int(request.data.get("quantity"))
        except (TypeError, ValueError):
            return Response({"quantity": ["Enter a whole number."]}, status=status.HTTP_400_BAD_REQUEST)
        if quantity < 1:
            return Response({"quantity": ["Quantity must be at least one."]}, status=status.HTTP_400_BAD_REQUEST)
        variant = ProductVariant.objects.select_for_update().get(pk=line.variant_id)
        if (not variant.is_available or not variant.product.is_active or not variant.product.category.is_active
                or quantity > variant.stock_quantity):
            return Response({"quantity": [f"This variation is unavailable or has only {variant.stock_quantity} units in stock."]},
                            status=status.HTTP_400_BAD_REQUEST)
        line.quantity = quantity
        line.save(update_fields=("quantity", "updated_at"))
        return Response(CartItemSerializer(line, context={"request": request}).data)

    def delete(self, request, *args, **kwargs):
        line = self.get_object()
        line.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
