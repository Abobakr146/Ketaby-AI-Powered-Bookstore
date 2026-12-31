"""Reading entitlements for the digital library.

This is the purchase-entitlement slice of the library described in
docs/digital-bookstore-guide.md, adapted to the current Django `User` /
`Order` / `OrderItem` schema. Subscriptions (sitewide grants) and channels are
deliberately deferred; access decisions go through
`apps.library.services.access` so they can be added later in one place.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.catalog.models import Book, DigitalAsset
from apps.core.models.timestamped import TimestampedModel
from apps.core.models.uuid import UUIDModel


class Entitlement(UUIDModel, TimestampedModel):
    class Scope(models.TextChoices):
        BOOK = "book", "Book"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="entitlements",
    )
    scope = models.CharField(max_length=20, choices=Scope.choices, default=Scope.BOOK)
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="entitlements"
    )
    order_item = models.OneToOneField(
        "orders.OrderItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entitlement",
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING
    )
    granted_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revocation_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        status="pending",
                        revoked_at__isnull=True,
                        granted_at__isnull=True,
                    )
                    | models.Q(
                        status="active",
                        granted_at__isnull=False,
                        revoked_at__isnull=True,
                    )
                    | models.Q(status="revoked", revoked_at__isnull=False)
                ),
                name="entitlement_status_consistency",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expires_at__isnull=True)
                    | models.Q(granted_at__isnull=True)
                    | models.Q(expires_at__gt=models.F("granted_at"))
                ),
                name="entitlement_expiry_after_grant",
            ),
        ]
        indexes = [
            models.Index(
                fields=("user", "book", "status"),
                name="ent_user_book_status_idx",
            ),
            models.Index(
                fields=("user", "status"), name="ent_user_status_idx"
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}
        if self.scope != self.Scope.BOOK:
            errors["scope"] = "Only book-scoped entitlements are supported."
        if self.status == self.Status.PENDING and self.granted_at is not None:
            errors["granted_at"] = "Pending entitlements cannot have a grant time."
        if self.status == self.Status.ACTIVE:
            if self.granted_at is None:
                errors["granted_at"] = "Active entitlements require a grant time."
            if self.revoked_at is not None:
                errors["revoked_at"] = "Active entitlements cannot be revoked."
        if self.status == self.Status.REVOKED and self.revoked_at is None:
            errors["revoked_at"] = "Revoked entitlements require a revocation time."
        if (
            self.expires_at
            and self.granted_at
            and self.expires_at <= self.granted_at
        ):
            errors["expires_at"] = "Expiry must be after the grant time."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.user_id} · {self.book_id} · {self.status}"


class EntitlementAsset(UUIDModel):
    entitlement = models.ForeignKey(
        Entitlement, on_delete=models.CASCADE, related_name="assets"
    )
    asset = models.ForeignKey(
        DigitalAsset, on_delete=models.PROTECT, related_name="entitlement_links"
    )
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, related_name="entitlement_asset_links"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("entitlement", "asset"),
                name="entitlement_asset_unique_pair",
            ),
        ]
        indexes = [
            models.Index(
                fields=("book", "asset"), name="ent_asset_book_asset_idx"
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.entitlement_id
            and self.asset_id
            and self.asset.book_id != self.entitlement.book_id
        ):
            raise ValidationError("Asset must belong to the entitlement's book.")
        if (
            self.entitlement_id
            and self.book_id
            and self.book_id != self.entitlement.book_id
        ):
            raise ValidationError("Book must match the entitlement's book.")

    def save(self, *args, **kwargs):
        if self.entitlement_id and not self.book_id:
            self.book_id = self.entitlement.book_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.entitlement_id} → {self.asset_id}"
