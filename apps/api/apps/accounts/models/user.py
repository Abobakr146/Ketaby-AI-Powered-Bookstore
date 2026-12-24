from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


class User(UUIDModel, TimestampedModel, AbstractUser):
    # JSON object as text: {"language": ..., "format": ..., "pace": ..., "goalTarget": int}
    preferences = models.TextField(blank=True, default="")
    age = models.SmallIntegerField(null=True, blank=True)
    # Google's stable account identifier (the OIDC "sub" claim). Set only for
    # accounts linked through Google sign-in; NULL for email/password-only
    # users. Unique so two Google accounts can never share one login.
    google_id = models.CharField(max_length=255, blank=True, null=True, unique=True, db_index=True)

    def __str__(self):
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.username
