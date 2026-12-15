from django.db import models

from apps.core.models import TimestampedModel


class Author(TimestampedModel):
    name = models.CharField(max_length=255)
    photo_url = models.URLField(max_length=4096)
    email = models.EmailField()
    about = models.TextField()

    def __str__(self):
        return self.name