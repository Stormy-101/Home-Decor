from rest_framework import serializers
from .models import PaymentAttempt


class PaymentAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentAttempt
        fields = ("id", "phone_number", "amount", "status", "checkout_request_id", "result_code",
                  "result_description", "mpesa_receipt_number", "transaction_date", "created_at", "updated_at")
        read_only_fields = fields
