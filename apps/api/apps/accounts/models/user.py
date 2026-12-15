from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


class User(UUIDModel, TimestampedModel, AbstractUser):
    preferences = models.CharField(max_length=255, blank=True, default="")
    age = models.SmallIntegerField(null=True, blank=True)

    def __str__(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.username
