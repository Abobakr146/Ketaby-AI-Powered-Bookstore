"""Idempotently create the Ketaby staff permission groups."""

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db.models import Q

CATALOG_ORDERS_GROUPS = (
    (
        "Catalog & Orders Staff",
        Permission.objects.filter(
            content_type__app_label__in=("catalog", "orders", "reviews")
        ).filter(Q(codename__startswith="view_") | Q(codename__startswith="change_")),
    ),
    (
        "Moderators",
        Permission.objects.filter(
            content_type__app_label="reviews",
            codename__in=("view_review", "change_review"),
        ),
    ),
)


class Command(BaseCommand):
    help = "Create/update staff groups for catalog, orders, and review moderation."

    def handle(self, *args, **options):
        for name, permissions in CATALOG_ORDERS_GROUPS:
            group, created = Group.objects.get_or_create(name=name)
            group.permissions.set(permissions)
            action = "Created" if created else "Updated"
            self.stdout.write(
                self.style.SUCCESS(
                    f"{action} group '{name}' with {permissions.count()} permissions."
                )
            )
        self.stdout.write(
            "Assign staff via Admin → Users or: "
            "user.groups.add(Group.objects.get(name='Catalog & Orders Staff'))"
        )
