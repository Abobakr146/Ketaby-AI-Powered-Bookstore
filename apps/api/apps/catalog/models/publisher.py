from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


class Publisher(UUIDModel, TimestampedModel):
    name = models.CharField(max_length=255)
    photo_url = models.URLField(max_length=4096, blank=True, default="")
    website_url = models.URLField(max_length=4096, blank=True, default="")
    about = models.TextField(blank=True, default="")

    def __str__(self):
        return self.name
