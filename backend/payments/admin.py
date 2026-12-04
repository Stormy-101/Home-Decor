from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import PaystackTransaction, PaymentAttempt


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(ModelAdmin):
    list_display = ("order", "status", "amount", "phone_number", "mpesa_receipt_number", "created_at")
    list_filter = ("status", "provider", "created_at")
    search_fields = ("order__order_number", "merchant_request_id", "checkout_request_id", "mpesa_receipt_number", "phone_number")
    readonly_fields = ("order", "provider", "phone_number", "amount", "status", "merchant_request_id",
                       "checkout_request_id", "result_code", "result_description", "mpesa_receipt_number",
                       "transaction_date", "callback_received_at", "callback_fingerprint", "verified_at",
                       "created_at", "updated_at")
    list_per_page = 25

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaystackTransaction)
class PaystackTransactionAdmin(ModelAdmin):
    list_display = ("reference", "order", "amount", "currency", "status", "provider_transaction_id", "created_at")
    list_filter = ("status", "currency", "created_at")
    search_fields = ("reference", "order__order_number", "email", "provider_transaction_id")
    readonly_fields = tuple(field.name for field in PaystackTransaction._meta.fields)
    list_per_page = 25

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
