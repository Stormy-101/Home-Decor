from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAdminUser
from .models import HeroCampaign, Product
from .serializers import ProductSerializer
from .campaign_serializers import HeroCampaignSerializer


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


class CurrentHeroCampaignView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        campaign = HeroCampaign.objects.eligible().order_by("-priority", "starts_at", "-created_at").first()
        if campaign is None:
            return Response(None)
        return Response(HeroCampaignSerializer(campaign, context={"request": request}).data)
