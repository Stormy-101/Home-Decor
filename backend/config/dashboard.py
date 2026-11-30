from django.db.models import Sum

from accounts.models import CustomerProfile
from orders.models import Order
from products.models import Product, ProductVariant


def dashboard_callback(request, context):
    """Add live store metrics, limited to the user's model view permissions."""
    can_view_orders = request.user.has_perm("orders.view_order")
    can_view_customers = request.user.has_perm("accounts.view_customerprofile")
    can_view_products = request.user.has_perm("products.view_product")
    can_view_stock = request.user.has_perm("products.view_productvariant")
    context["welcome_text"] = "Your considered view of the HEARTH & HAVEN store."
    context["metrics"] = [
        {"label": "Paid revenue", "value": Order.objects.filter(payment_status=Order.PaymentStatus.PAID).aggregate(total=Sum("grand_total"))["total"] or 0, "prefix": "KES", "visible": can_view_orders},
        {"label": "Total orders", "value": Order.objects.count(), "visible": can_view_orders},
        {"label": "Pending fulfilment", "value": Order.objects.filter(fulfilment_status=Order.FulfilmentStatus.PENDING).count(), "visible": can_view_orders},
        {"label": "Registered customers", "value": CustomerProfile.objects.count(), "visible": can_view_customers},
        {"label": "Products in catalogue", "value": Product.objects.count(), "visible": can_view_products},
        {"label": "Products with zero-stock variants", "value": Product.objects.filter(variants__stock_quantity=0).distinct().count(), "visible": can_view_stock},
    ]
    return context
