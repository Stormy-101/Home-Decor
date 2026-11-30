from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline
from .models import Cart, CartItem


class CartItemInline(TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_display = ("customer", "updated_at")
    search_fields = ("customer__email",)
    inlines = (CartItemInline,)
    readonly_fields = ("created_at", "updated_at")


@admin.register(CartItem)
class CartItemAdmin(ModelAdmin):
    list_display = ("cart", "variant", "quantity", "updated_at")
    search_fields = ("cart__customer__email", "variant__sku")
    readonly_fields = ("created_at", "updated_at")
