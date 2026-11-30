from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import CustomerProfile, DeliveryAddress
from .serializers import CustomerProfileSerializer, DeliveryAddressSerializer, RegistrationSerializer


class RegistrationView(generics.CreateAPIView):
    permission_classes = (permissions.AllowAny,)
    serializer_class = RegistrationSerializer


class CustomerProfileView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get_profile(self):
        profile, _ = CustomerProfile.objects.get_or_create(
            user=self.request.user,
            defaults={"full_name": self.request.user.get_full_name() or self.request.user.username,
                      "phone_number": ""},
        )
        return profile

    def get(self, request):
        return Response(CustomerProfileSerializer(self.get_profile()).data)

    def patch(self, request):
        profile = self.get_profile()
        serializer = CustomerProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()
        request.user.first_name = profile.full_name[:150]
        request.user.save(update_fields=("first_name",))
        return Response(serializer.data)


class AddressListCreateView(generics.ListCreateAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = DeliveryAddressSerializer

    def get_queryset(self):
        return DeliveryAddress.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = DeliveryAddressSerializer

    def get_queryset(self):
        return DeliveryAddress.objects.filter(user=self.request.user)
