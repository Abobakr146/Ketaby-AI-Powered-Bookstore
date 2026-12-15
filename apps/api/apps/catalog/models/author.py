from django.db import models

from apps.core.models import TimestampedModel


class Author(TimestampedModel):
    name = models.CharField(max_length=255)
    photo_url = models.URLField(max_length=4096, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    about = models.TextField(blank=True, default="")

    def __str__(self):
        return self.name
