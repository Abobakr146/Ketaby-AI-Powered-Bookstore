from django.db import models

from apps.core.models.timestamped import TimestampedModel


class Category(TimestampedModel):
    name = models.CharField(max_length=255)
    parent = models.ForeignKey(
        "self",
        on_delete=models.DO_NOTHING
    )
    slug = models.SlugField(
        max_length=255,
        unique=True
    )

    def __str__(self):
        return self.name