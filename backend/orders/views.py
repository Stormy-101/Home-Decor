from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.models import DeliveryAddress
from cart.models import Cart, CartItem
from products.models import ProductVariant
from .models import DeliveryZone, Order, OrderItem
from .serializers import DeliveryZoneSerializer, OrderSerializer


class DeliveryZoneViewSet(viewsets.ModelViewSet):
    serializer_class = DeliveryZoneSerializer
    queryset = DeliveryZone.objects.all()

    def get_queryset(self):
        zones = super().get_queryset()
        if not (self.request.user and self.request.user.is_staff):
            zones = zones.filter(is_active=True)
        return zones

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [permissions.IsAdminUser()]
        return [permissions.AllowAny()]


class CustomerOrderListView(generics.ListAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related("items")


class CustomerOrderDetailView(generics.RetrieveAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related("items")


class CheckoutView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    @transaction.atomic
    def post(self, request):
        address = get_object_or_404(DeliveryAddress, pk=request.data.get("address_id"), user=request.user)
        payment_method = request.data.get("payment_method", Order.PaymentMethod.CASH_ON_DELIVERY)
        if payment_method not in Order.PaymentMethod.values:
            raise ValidationError({"payment_method": "Choose a supported payment method."})

        cart = get_object_or_404(Cart.objects.select_for_update(), customer=request.user)
        lines = list(CartItem.objects.select_for_update().filter(cart=cart).select_related("variant", "variant__product"))
        if not lines:
            raise ValidationError({"cart": "Your cart is empty."})

        variant_ids = [line.variant_id for line in lines]
        locked_variants = {
            variant.pk: variant for variant in ProductVariant.objects.select_for_update()
            .filter(pk__in=variant_ids).select_related("product").order_by("pk")
        }
        # A town-specific fee takes precedence; otherwise use a configured county-wide zone.
        zone = DeliveryZone.objects.select_for_update().filter(
            county__iexact=address.county, town__iexact=address.town, is_active=True
        ).first()
        if zone is None:
            zone = DeliveryZone.objects.select_for_update().filter(
                county__iexact=address.county, town="", is_active=True
            ).first()
        if zone is None:
            raise ValidationError({"delivery": "Delivery is not yet configured for this location."})

        subtotal = Decimal("0.00")
        for line in lines:
            variant = locked_variants.get(line.variant_id)
            if (variant is None or not variant.is_available or not variant.product.is_active
                    or not variant.product.category.is_active):
                raise ValidationError({"cart": f"{line.variant} is no longer available. Remove it before checkout."})
            if line.quantity > variant.stock_quantity:
                raise ValidationError({"cart": f"Only {variant.stock_quantity} units of {variant.product.name} ({variant.colour}) remain."})
            subtotal += variant.product.price * line.quantity

        delivery_snapshot = {"label": address.label, "county": address.county, "town": address.town,
                             "estate": address.estate, "building": address.building, "street": address.street,
                             "delivery_instructions": address.delivery_instructions}
        discount = Decimal("0.00")
        grand_total = subtotal + zone.fee - discount
        order = Order.objects.create(customer=request.user, address_snapshot=delivery_snapshot,
                                     payment_method=payment_method, subtotal=subtotal, delivery_fee=zone.fee,
                                     discount=discount, grand_total=grand_total)
        for line in lines:
            variant = locked_variants[line.variant_id]
            price = variant.product.price
            OrderItem.objects.create(order=order, product=variant.product, variant=variant,
                                     product_name=variant.product.name, colour=variant.colour, sku=variant.sku,
                                     quantity=line.quantity, unit_price=price, subtotal=price * line.quantity)
            variant.stock_quantity -= line.quantity
            variant.save(update_fields=("stock_quantity",))
        CartItem.objects.filter(pk__in=[line.pk for line in lines]).delete()
        return Response(OrderSerializer(order, context={"request": request}).data, status=status.HTTP_201_CREATED)


class AdminOrderListView(generics.ListAPIView):
    permission_classes = (permissions.IsAdminUser,)
    serializer_class = OrderSerializer

    def get_queryset(self):
        queryset = Order.objects.select_related("customer").prefetch_related("items")
        fulfilment = self.request.query_params.get("fulfilment_status")
        payment = self.request.query_params.get("payment_status")
        search = self.request.query_params.get("search", "").strip()
        if fulfilment:
            queryset = queryset.filter(fulfilment_status=fulfilment)
        if payment:
            queryset = queryset.filter(payment_status=payment)
        if search:
            queryset = queryset.filter(Q(order_number__icontains=search) | Q(customer__email__icontains=search)
                                       | Q(customer__customer_profile__full_name__icontains=search))
        return queryset


class AdminOrderDetailView(generics.RetrieveAPIView):
    permission_classes = (permissions.IsAdminUser,)
    serializer_class = OrderSerializer
    queryset = Order.objects.select_related("customer").prefetch_related("items")


class AdminOrderFulfilmentView(APIView):
    permission_classes = (permissions.IsAdminUser,)

    @transaction.atomic
    def patch(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update().prefetch_related("items__variant"), pk=pk)
        new_status = request.data.get("fulfilment_status")
        if new_status not in Order.FulfilmentStatus.values:
            raise ValidationError({"fulfilment_status": "Choose a valid fulfilment status."})
        if order.fulfilment_status == Order.FulfilmentStatus.CANCELLED and new_status != Order.FulfilmentStatus.CANCELLED:
            raise ValidationError({"fulfilment_status": "Cancelled orders cannot be reopened."})
        if new_status == Order.FulfilmentStatus.CANCELLED and order.fulfilment_status != Order.FulfilmentStatus.CANCELLED:
            items = list(order.items.all())
            variants = {v.pk: v for v in ProductVariant.objects.select_for_update()
                        .filter(pk__in=[item.variant_id for item in items if item.variant_id]).order_by("pk")}
            for item in items:
                if item.variant_id in variants:
                    variant = variants[item.variant_id]
                    variant.stock_quantity += item.quantity
                    variant.save(update_fields=("stock_quantity",))
        order.fulfilment_status = new_status
        order.save(update_fields=("fulfilment_status", "updated_at"))
        return Response(OrderSerializer(order, context={"request": request}).data)
