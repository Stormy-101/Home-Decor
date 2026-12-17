from decimal import Decimal
import re
import secrets
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.models import DeliveryAddress
from accounts.models import CustomerProfile
from cart.models import Cart, CartItem
from products.models import ProductVariant
from .models import DeliveryZone, Order, OrderItem
from .serializers import DeliveryZoneSerializer, OrderSerializer
from config.guest import GuestCheckoutThrottle, guest_token


def canonical_phone(value):
    value = re.sub(r"[\s()+-]", "", str(value or ""))
    return "254" + value[1:] if value.startswith("0") else value


class OrderTrackRateThrottle(AnonRateThrottle):
    scope = "order_track"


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


class TrackOrderView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (OrderTrackRateThrottle,)

    def post(self, request):
        reference = str(request.data.get("order_reference", "")).strip().upper()
        phone = str(request.data.get("phone_number", "")).strip()
        order = Order.objects.filter(order_number__iexact=reference).select_related("customer").prefetch_related("items").first()
        expected = canonical_phone(phone)
        stored = order.guest_phone if order else ""
        if order and order.customer_id:
            profile = CustomerProfile.objects.filter(user=order.customer).first()
            stored = stored or (profile.phone_number if profile else "")
        normalized_stored = canonical_phone(stored)
        if order is None or not expected or not normalized_stored or not secrets.compare_digest(normalized_stored, expected):
            return Response({"detail": "We could not verify that order reference and phone number."}, status=status.HTTP_404_NOT_FOUND)
        return Response(OrderSerializer(order, context={"request": request}).data)


class CheckoutView(APIView):
    permission_classes = (permissions.AllowAny,)
    throttle_classes = (GuestCheckoutThrottle,)

    @transaction.atomic
    def post(self, request):
        customer = request.user if request.user.is_authenticated else None
        address_id = request.data.get("address_id")
        if address_id:
            if customer is None:
                raise ValidationError({"address_id": "Saved addresses require an account."})
            address = get_object_or_404(DeliveryAddress, pk=address_id, user=customer)
            guest_name = request.user.get_full_name() or request.user.username
            guest_email = request.user.email
            profile = CustomerProfile.objects.filter(user=customer).first()
            guest_phone = canonical_phone(profile.phone_number if profile else "")
        else:
            required = ("name", "email", "phone_number", "county", "town")
            missing = [field for field in required if not str(request.data.get(field, "")).strip()]
            if missing:
                raise ValidationError({field: "This field is required." for field in missing})
            guest_name = str(request.data["name"]).strip()[:160]
            guest_email = str(request.data["email"]).strip()[:254]
            guest_phone = canonical_phone(request.data["phone_number"])[:30]
            try:
                validate_email(guest_email)
            except DjangoValidationError as exc:
                raise ValidationError({"email": "Enter a valid email address."}) from exc
            if not guest_name or not guest_phone.isdigit() or not 9 <= len(guest_phone) <= 15:
                raise ValidationError({"contact": "Enter a valid name and phone number."})
            address = None
        payment_method = request.data.get("payment_method", Order.PaymentMethod.CASH_ON_DELIVERY)
        if payment_method not in Order.PaymentMethod.values:
            raise ValidationError({"payment_method": "Choose a supported payment method."})

        cart_owner = {"customer": customer} if customer else {"guest_token": guest_token(request)}
        cart = get_object_or_404(Cart.objects.select_for_update(), **cart_owner)
        lines = list(CartItem.objects.select_for_update().filter(cart=cart).select_related("variant", "variant__product"))
        if not lines:
            raise ValidationError({"cart": "Your cart is empty."})

        if any(line.reserved_order_id and line.reserved_order.fulfilment_status != Order.FulfilmentStatus.CANCELLED
               for line in lines):
            raise ValidationError({"cart": "Finish your existing card checkout or remove its items before placing another order."})

        variant_ids = [line.variant_id for line in lines]
        locked_variants = {
            variant.pk: variant for variant in ProductVariant.objects.select_for_update()
            .filter(pk__in=variant_ids).select_related("product").order_by("pk")
        }
        # A town-specific fee takes precedence; otherwise use a configured county-wide zone.
        county = address.county if address else str(request.data["county"]).strip()
        town = address.town if address else str(request.data["town"]).strip()
        zone = DeliveryZone.objects.select_for_update().filter(
            county__iexact=county, town__iexact=town, is_active=True
        ).first()
        if zone is None:
            zone = DeliveryZone.objects.select_for_update().filter(
                county__iexact=county, town="", is_active=True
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

        delivery_snapshot = ({"label": address.label, "county": address.county, "town": address.town,
                             "estate": address.estate, "building": address.building, "street": address.street,
                             "delivery_instructions": address.delivery_instructions} if address else {
                             "label": "Delivery", "county": county, "town": town,
                             "estate": str(request.data.get("estate", ""))[:120],
                             "building": str(request.data.get("building", ""))[:120],
                             "street": str(request.data.get("street", ""))[:160],
                             "delivery_instructions": str(request.data.get("delivery_instructions", ""))[:2000]})
        discount = Decimal("0.00")
        grand_total = subtotal + zone.fee - discount
        order = Order.objects.create(customer=customer, guest_name=guest_name, guest_email=guest_email,
                                     guest_phone=guest_phone, address_snapshot=delivery_snapshot,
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
        purchased = CartItem.objects.filter(pk__in=[line.pk for line in lines])
        if payment_method == Order.PaymentMethod.CARD:
            purchased.update(reserved_order=order)
        else:
            purchased.delete()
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
            CartItem.objects.filter(reserved_order=order).update(reserved_order=None)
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
