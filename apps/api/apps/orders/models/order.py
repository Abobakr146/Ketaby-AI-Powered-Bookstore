from django.conf import settings
from django.db import models

from apps.core.models import TimestampedModel


class Order(TimestampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PLACED = "placed", "Placed"
        FULFILLED = "fulfilled", "Fulfilled"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    email = models.EmailField()
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    # Billing address is optional: digital orders (the primary storefront
    # flow) do not need a shipping address.
    street = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=127, blank=True, default="")
    state = models.CharField(max_length=127, blank=True, default="")
    postal_code = models.CharField(max_length=31, blank=True, default="")
    country = models.CharField(max_length=127, default="United States")
    phone = models.CharField(max_length=32, blank=True, default="")
    payment_method = models.CharField(max_length=20, default="card")
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    discount_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    tax_total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PLACED
    )

    def __str__(self):
        return f"Order #{self.pk} ({self.email})"
