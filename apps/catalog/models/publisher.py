from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


class Publisher(UUIDModel, TimestampedModel):
    name = models.CharField(max_length=255)
    photo_url = models.URLField(max_length=4096)
    website_url = models.URLField(max_length=4096)
    about = models.TextField()

    def __str__(self):
        return self.name