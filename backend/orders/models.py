import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class DeliveryZone(models.Model):
    county = models.CharField(max_length=100)
    town = models.CharField(max_length=100, blank=True, help_text="Leave blank to cover the whole county.")
    fee = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("county", "town")
        constraints = [
            models.UniqueConstraint(fields=("county", "town"), name="unique_delivery_county_town"),
            models.CheckConstraint(condition=Q(fee__gte=0), name="delivery_fee_nonnegative"),
        ]

    def __str__(self):
        return f"{self.county}{', ' + self.town if self.town else ' (county-wide)'} — KES {self.fee}"


class Order(models.Model):
    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    class FulfilmentStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        PROCESSING = "processing", "Processing"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        CASH_ON_DELIVERY = "cash_on_delivery", "Cash on delivery"
        MPESA = "mpesa", "M-Pesa"
        MOBILE_MONEY = "mobile_money", "Mobile money (coming soon)"
        CARD = "card", "Visa or Mastercard"

    order_number = models.CharField(max_length=24, unique=True, editable=False)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders", null=True, blank=True)
    guest_name = models.CharField(max_length=160, blank=True)
    guest_email = models.EmailField(blank=True)
    guest_phone = models.CharField(max_length=30, blank=True, db_index=True)
    address_snapshot = models.JSONField()
    payment_method = models.CharField(max_length=32, choices=PaymentMethod.choices, default=PaymentMethod.CASH_ON_DELIVERY)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    payment_status = models.CharField(max_length=16, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    fulfilment_status = models.CharField(max_length=16, choices=FulfilmentStatus.choices, default=FulfilmentStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(condition=Q(subtotal__gte=0), name="order_subtotal_nonnegative"),
            models.CheckConstraint(condition=Q(delivery_fee__gte=0), name="order_delivery_fee_nonnegative"),
            models.CheckConstraint(condition=Q(discount__gte=0), name="order_discount_nonnegative"),
            models.CheckConstraint(condition=Q(grand_total__gte=0), name="order_total_nonnegative"),
            models.CheckConstraint(condition=Q(grand_total=F("subtotal") + F("delivery_fee") - F("discount")),
                                    name="order_total_matches_components"),
        ]

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"HH-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("products.Product", on_delete=models.SET_NULL, null=True, blank=True, related_name="order_items")
    variant = models.ForeignKey("products.ProductVariant", on_delete=models.SET_NULL, null=True, blank=True, related_name="order_items")
    product_name = models.CharField(max_length=200)
    colour = models.CharField(max_length=60)
    sku = models.CharField(max_length=80)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=1), name="order_item_quantity_positive"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="order_item_price_nonnegative"),
            models.CheckConstraint(condition=Q(subtotal__gte=0), name="order_item_subtotal_nonnegative"),
        ]

    def __str__(self):
        return f"{self.product_name} ({self.colour}) × {self.quantity}"
