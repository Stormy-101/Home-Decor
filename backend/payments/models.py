from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class PaymentAttempt(models.Model):
    class Status(models.TextChoices):
        INITIATING = "initiating", "Initiating"
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        INITIATION_FAILED = "initiation_failed", "Initiation failed"
        UNKNOWN = "unknown", "Unknown provider result"

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="payment_attempts")
    provider = models.CharField(max_length=20, default="daraja", editable=False)
    phone_number = models.CharField(max_length=12)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(1)])
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.INITIATING)
    merchant_request_id = models.CharField(max_length=100, blank=True, db_index=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True, unique=True)
    result_code = models.CharField(max_length=24, blank=True)
    result_description = models.CharField(max_length=500, blank=True)
    mpesa_receipt_number = models.CharField(max_length=32, blank=True, null=True, unique=True)
    transaction_date = models.DateTimeField(null=True, blank=True)
    callback_received_at = models.DateTimeField(null=True, blank=True)
    callback_fingerprint = models.CharField(max_length=64, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [models.CheckConstraint(condition=Q(amount__gte=1), name="payment_attempt_amount_positive")]

    def __str__(self):
        return f"{self.order.order_number} · {self.status}"
