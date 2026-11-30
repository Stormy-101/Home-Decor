import json
from django.db import transaction
from rest_framework import serializers
from .models import Product, ProductImage, ProductVariant


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ("id", "image", "alt_text", "position", "created_at")
        read_only_fields = ("id", "created_at")


class ProductVariantSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(required=False)

    class Meta:
        model = ProductVariant
        fields = ("id", "colour", "sku", "stock_quantity", "is_available")
        extra_kwargs = {"sku": {"validators": []}}

    def validate_sku(self, value):
        value = value.strip()
        existing = ProductVariant.objects.filter(sku=value).first()
        parent = self.parent
        while parent is not None and not isinstance(parent, ProductSerializer):
            parent = getattr(parent, "parent", None)
        product = getattr(parent, "instance", None)
        if existing and (product is None or existing.product_id != product.pk):
            raise serializers.ValidationError("A variant with this SKU already exists.")
        return value

    def validate_colour(self, value):
        return value.strip()

    def validate_stock_quantity(self, value):
        if value < 0:
            raise serializers.ValidationError("Stock quantity cannot be negative.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    variants = ProductVariantSerializer(many=True, required=False)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    uploads = serializers.ListField(child=serializers.ImageField(), write_only=True, required=False)

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "description", "price", "category", "category_name", "category_slug",
                  "is_featured", "is_active", "images", "uploads", "variants", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_at", "updated_at")

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Product name cannot be blank.")
        return value

    def to_internal_value(self, data):
        # Multipart forms carry nested variant data as JSON text.
        if hasattr(data, "get") and isinstance(data.get("variants"), str):
            data = {key: data.getlist(key) if hasattr(data, "getlist") and key == "uploads" else data.get(key)
                    for key in data}
            try:
                data["variants"] = json.loads(data["variants"])
            except (TypeError, ValueError):
                raise serializers.ValidationError({"variants": "Variants must be valid JSON."})
        return super().to_internal_value(data)

    def validate_category(self, value):
        if not value.is_active and not (self.context["request"].user.is_staff):
            raise serializers.ValidationError("Choose an active category.")
        return value

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Price cannot be negative.")
        return value

    def validate_variants(self, variants):
        colours, skus = set(), set()
        for variant in variants:
            colour = variant["colour"].strip().casefold()
            sku = variant["sku"].strip().casefold()
            if not colour or colour in colours:
                raise serializers.ValidationError("Each variant must have a unique colour.")
            if not sku or sku in skus:
                raise serializers.ValidationError("Each variant must have a unique SKU.")
            colours.add(colour)
            skus.add(sku)
        return variants

    @transaction.atomic
    def create(self, validated_data):
        uploads = validated_data.pop("uploads", [])
        variants = validated_data.pop("variants", [])
        product = Product.objects.create(**validated_data)
        self._save_related(product, uploads, variants)
        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        uploads = validated_data.pop("uploads", [])
        variants = validated_data.pop("variants", None)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.save()
        self._save_related(instance, uploads, variants)
        return instance

    @staticmethod
    def _save_related(product, uploads, variants):
        for image in uploads:
            ProductImage.objects.create(product=product, image=image, alt_text=product.name,
                                        position=product.images.count())
        if variants is not None:
            # Preserve IDs when possible and replace the submitted variant set atomically at serializer level.
            existing = {v.pk: v for v in product.variants.all()}
            retained = set()
            for data in variants:
                variant_id = data.pop("id", None)
                if variant_id and variant_id in existing:
                    variant = existing[variant_id]
                    for key, value in data.items():
                        setattr(variant, key, value)
                    variant.save()
                    retained.add(variant.pk)
                else:
                    retained.add(ProductVariant.objects.create(product=product, **data).pk)
            product.variants.exclude(pk__in=retained).delete()
