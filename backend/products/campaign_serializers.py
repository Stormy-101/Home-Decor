from rest_framework import serializers

from .models import HeroCampaign


class HeroCampaignSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    mobile_image_url = serializers.SerializerMethodField()

    class Meta:
        model = HeroCampaign
        fields = ("heading", "description", "image_url", "mobile_image_url", "discount_badge", "cta_text", "cta_url")

    def _image_url(self, field):
        if not field:
            return None
        url = field.url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url

    def get_image_url(self, obj):
        return self._image_url(obj.image)

    def get_mobile_image_url(self, obj):
        return self._image_url(obj.mobile_image)
