import uuid
from pathlib import Path

from django.contrib.auth.models import AbstractUser
from django.db import models


def avatar_path(instance, filename):
    return f"avatars/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class User(AbstractUser):
    class Role(models.TextChoices):
        USER = "user", "User"
        CREATOR = "creator", "Creator"

    name = models.CharField(max_length=120, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.USER)
    avatar = models.ImageField(upload_to=avatar_path, blank=True)
    # Picture from the OAuth provider, used until the user uploads their own.
    avatar_url = models.URLField(max_length=500, blank=True)
    provider = models.CharField(max_length=20, blank=True)
    provider_uid = models.CharField(max_length=100, blank=True)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_uid"],
                condition=~models.Q(provider=""),
                name="unique_social_identity",
            )
        ]

    @property
    def is_creator(self):
        return self.role == self.Role.CREATOR

    @property
    def display_name(self):
        return self.name or self.username

    @property
    def picture(self):
        return f"/media/{self.avatar.name}" if self.avatar else self.avatar_url
