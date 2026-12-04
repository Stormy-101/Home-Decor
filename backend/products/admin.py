from django.contrib import admin
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline
from .models import HeroCampaign, Product, ProductImage, ProductVariant


@admin.register(HeroCampaign)
class HeroCampaignAdmin(ModelAdmin):
    list_display = ("campaign_name", "heading", "is_active", "priority", "starts_at", "ends_at", "updated_at")
    list_filter = ("is_active", "starts_at", "ends_at")
    search_fields = ("campaign_name", "heading", "description")
    list_editable = ("is_active", "priority")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        ("Campaign", {"fields": ("campaign_name", "heading", "description", "image", "mobile_image", "discount_badge")}),
        ("Call to action", {"fields": ("cta_text", "cta_url")}),
        ("Schedule and display", {"fields": ("starts_at", "ends_at", "is_active", "priority")}),
        ("Record", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )
    list_per_page = 25
    ordering = ("-priority", "starts_at")


class ProductImageInline(TabularInline):
    model = ProductImage
    extra = 0
    fields = ("image_preview", "image", "alt_text", "position")
    readonly_fields = ("image_preview",)

    @admin.display(description="Preview")
    def image_preview(self, obj):
        if not obj or not obj.image:
            return "—"
        return format_html('<img src="{}" alt="{}" style="max-height:72px;max-width:110px;object-fit:cover;border-radius:8px;" />', obj.image.url, obj.alt_text or "Product image")


class ProductVariantInline(TabularInline):
    model = ProductVariant
    extra = 0


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = ("name", "category", "price", "is_featured", "is_active", "updated_at")
    list_filter = ("is_active", "is_featured", "category")
    search_fields = ("name", "slug", "variants__sku")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (ProductImageInline, ProductVariantInline)
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 25
    ordering = ("name",)


@admin.register(ProductImage)
class ProductImageAdmin(ModelAdmin):
    list_display = ("product", "position", "created_at")
    list_filter = ("created_at",)
    search_fields = ("product__name", "alt_text")
    readonly_fields = ("created_at",)
    list_per_page = 25


@admin.register(ProductVariant)
class ProductVariantAdmin(ModelAdmin):
    list_display = ("product", "colour", "sku", "stock_quantity", "is_available")
    list_filter = ("is_available",)
    search_fields = ("product__name", "colour", "sku")
    list_editable = ("stock_quantity", "is_available")
    list_per_page = 25
