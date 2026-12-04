"""Explicit, read-only catalogue functions exposed to Decor AI."""
from django.db.models import Q

from categories.models import Category
from products.models import Product


def _product_data(product):
    variants = list(product.variants.all())
    return {
        "id": product.pk,
        "name": product.name,
        "description": product.description,
        "price": str(product.price),
        "currency": "KES",
        "category": product.category.name,
        "available": any(variant.is_available and variant.stock_quantity > 0 for variant in variants),
        "variants": [
            {"colour": variant.colour, "available": variant.is_available and variant.stock_quantity > 0}
            for variant in variants
        ],
    }


def search_products(query, category=None, limit=5):
    """Search active products and their active categories by text."""
    query = str(query).strip()[:120]
    if not query:
        return {"products": []}
    try:
        limit = max(1, min(int(limit), 10))
    except (TypeError, ValueError):
        limit = 5
    products = Product.objects.filter(is_active=True, category__is_active=True).select_related("category").prefetch_related("variants")
    products = products.filter(Q(name__icontains=query) | Q(description__icontains=query) | Q(category__name__icontains=query))
    if category:
        products = products.filter(category__slug=str(category)[:120])
    return {"products": [_product_data(product) for product in products.order_by("name")[:limit]]}


def get_product(product_id):
    """Fetch one active product by its numeric catalogue ID."""
    try:
        product_id = int(product_id)
    except (TypeError, ValueError):
        return {"error": "Invalid product ID."}
    product = Product.objects.filter(pk=product_id, is_active=True, category__is_active=True).select_related("category").prefetch_related("variants").first()
    return {"product": _product_data(product)} if product else {"error": "No active catalogue product has that ID."}


def list_categories():
    """List active product categories and their active product counts."""
    categories = Category.objects.filter(is_active=True).order_by("name")
    return {"categories": [
        {"name": category.name, "slug": category.slug,
         "active_product_count": category.products.filter(is_active=True).count()}
        for category in categories
    ]}
