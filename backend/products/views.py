from rest_framework import viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAdminUser
from .models import Product
from .serializers import ProductSerializer


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    parser_classes = (JSONParser, MultiPartParser, FormParser)
    queryset = Product.objects.select_related("category").prefetch_related("images", "variants")

    def get_queryset(self):
        queryset = super().get_queryset()
        if not (self.request.user and self.request.user.is_staff):
            queryset = queryset.filter(is_active=True, category__is_active=True)
        return queryset

    def get_permissions(self):
        return [IsAdminUser()] if self.action in ("create", "update", "partial_update", "destroy") else []
