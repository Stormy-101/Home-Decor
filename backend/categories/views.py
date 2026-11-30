from rest_framework import viewsets
from rest_framework.permissions import IsAdminUser
from .models import Category
from .serializers import CategorySerializer


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    queryset = Category.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        if not (self.request.user and self.request.user.is_staff):
            qs = qs.filter(is_active=True)
        return qs

    def get_permissions(self):
        return [IsAdminUser()] if self.action in ("create", "update", "partial_update", "destroy") else []
