from django.conf import settings
from rest_framework import serializers

from .models import User


def validate_image_size(image):
    if image and image.size > settings.MAX_UPLOAD_BYTES:
        raise serializers.ValidationError("Images must be 5 MB or smaller.")
    return image


class ProfileSerializer(serializers.ModelSerializer):
    name = serializers.CharField(max_length=120, allow_blank=False, required=False)
    avatar = serializers.ImageField(write_only=True, required=False, validators=[validate_image_size])
    avatar_url = serializers.CharField(source="picture", read_only=True)

    class Meta:
        model = User
        fields = ["id", "name", "email", "role", "avatar", "avatar_url"]
        # The role is changed only through the dedicated endpoint.
        read_only_fields = ["id", "email", "role"]
