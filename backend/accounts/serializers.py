from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken
from .models import CustomerProfile, DeliveryAddress

User = get_user_model()


class RegistrationSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=160)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=30)
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name is required.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_password(self, value):
        email = str(self.initial_data.get("email", "")).strip().lower()
        validate_password(value, user=User(username=email, email=email))
        return value

    def validate_phone_number(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Phone number is required.")
        return value

    def create(self, validated_data):
        name = validated_data.pop("name")
        phone_number = validated_data.pop("phone_number").strip()
        email = validated_data["email"]
        user = User.objects.create_user(username=email, first_name=name[:150], email=email,
                                        password=validated_data["password"])
        CustomerProfile.objects.create(user=user, full_name=name, phone_number=phone_number)
        return user

    def to_representation(self, user):
        refresh = RefreshToken.for_user(user)
        profile = user.customer_profile
        return {"access": str(refresh.access_token), "refresh": str(refresh),
                "customer": {"id": user.pk, "name": profile.full_name, "email": user.email,
                             "phone_number": profile.phone_number}}


class CustomerProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = CustomerProfile
        fields = ("id", "full_name", "email", "phone_number", "created_at", "updated_at")
        read_only_fields = ("id", "email", "created_at", "updated_at")

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value


class DeliveryAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryAddress
        fields = ("id", "label", "county", "town", "estate", "building", "street",
                  "delivery_instructions", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        for field in ("county", "town"):
            value = attrs.get(field, getattr(self.instance, field, ""))
            if not value.strip():
                raise serializers.ValidationError({field: "This field is required."})
            attrs[field] = value.strip()
        return attrs
