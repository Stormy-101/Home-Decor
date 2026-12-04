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


class PaystackTransaction(models.Model):
    class Status(models.TextChoices):
        INITIALIZING = "initializing", "Initializing"
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Successful"
        FAILED = "failed", "Failed"
        ABANDONED = "abandoned", "Abandoned"

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="paystack_transactions")
    reference = models.CharField(max_length=80, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(1)])
    currency = models.CharField(max_length=3, default="KES")
    email = models.EmailField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INITIALIZING)
    authorization_url = models.URLField(max_length=1000, blank=True)
    provider_transaction_id = models.CharField(max_length=64, blank=True, db_index=True)
    channel = models.CharField(max_length=32, blank=True)
    gateway_response = models.CharField(max_length=500, blank=True)
    failure_reason = models.CharField(max_length=250, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("order", "status"), name="paystack_order_status_idx")]

    def __str__(self):
        return f"{self.reference} · {self.status}"


class PaystackWebhookEvent(models.Model):
    event_key = models.CharField(max_length=120, unique=True)
    event = models.CharField(max_length=80)
    reference = models.CharField(max_length=80, blank=True, db_index=True)
    payload_hash = models.CharField(max_length=64)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-received_at",)

    def __str__(self):
        return f"{self.event} · {self.reference or self.event_key}"
