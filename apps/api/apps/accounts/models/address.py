from django.db import models
from django_countries.fields import CountryField

from apps.accounts.models.user import User
from apps.core.models import TimestampedModel, UUIDModel


class Address(UUIDModel, TimestampedModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="addresses"
    )
    label = models.CharField(
        max_length=63,
        blank=True
    )
    street = models.CharField(max_length=255)
    city = models.CharField(max_length=127)
    state = models.CharField(
        max_length=127,
        blank=True
    )
    postal_code = models.CharField(max_length=31)
    country = CountryField()
    is_default = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "addresses"

    def __str__(self):
        return f"{self.street}, {self.city}, {self.country.name}"
