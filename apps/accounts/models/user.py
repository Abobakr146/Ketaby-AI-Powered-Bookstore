from django.contrib.auth.models import AbstractUser

from django.db import models
from apps.core.models import TimestampedModel, UUIDModel


class User(UUIDModel, TimestampedModel, AbstractUser):
    preferences = models.CharField(max_length=255)
    age = models.SmallIntegerField()
    is_active = models.BooleanField()
    
    
    def __str__(self):
        return f"{self.last_name} {self.last_name}"

