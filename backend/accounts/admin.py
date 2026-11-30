from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import CustomerProfile, DeliveryAddress


@admin.register(CustomerProfile)
class CustomerProfileAdmin(ModelAdmin):
    list_display = ("full_name", "user", "phone_number", "updated_at")
    search_fields = ("full_name", "user__email", "phone_number")
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 25


@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(ModelAdmin):
    list_display = ("label", "user", "town", "county", "updated_at")
    search_fields = ("user__email", "town", "county", "estate")
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 25
