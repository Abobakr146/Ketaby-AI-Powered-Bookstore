"""Shared staff/admin permission and field policy.

Used by the staff REST API (`apps.admin_api`) and available to the legacy
Django admin so the two interfaces cannot drift while both exist.
"""

from django.core.exceptions import PermissionDenied

# Import-managed Book fields: editable by superusers only.
BOOK_IMPORT_FIELDS = ("meta_data", "drm_protected", "subscription_eligible")
BOOK_IMPORT_FIELDS_API = ("metaData", "drmProtected", "subscriptionEligible")

MODEL_APP_LABELS = {
    "book": "catalog",
    "author": "catalog",
    "category": "catalog",
    "publisher": "catalog",
    "order": "orders",
    "review": "reviews",
    "reviewhelpfulvote": "reviews",
    "user": "accounts",
    "address": "accounts",
}

# Deletions that stay superuser-only regardless of granted permissions.
SUPERUSER_ONLY_DELETE = frozenset({"order", "review", "user", "address"})


def is_staff_member(user):
    """True for an authenticated, active staff account."""
    return bool(
        user
        and getattr(user, "is_authenticated", False)
        and getattr(user, "is_active", False)
        and getattr(user, "is_staff", False)
    )


def has_perm(user, perm):
    """Staff check plus Django model permission (superusers pass all)."""
    if not is_staff_member(user):
        return False
    return bool(user.is_superuser or user.has_perm(perm))


def require_perm(user, perm):
    if not has_perm(user, perm):
        raise PermissionDenied(f"Missing permission: {perm}.")


def accounts_allowed(user):
    """Users/Addresses contain PII: superuser-only even if perms are granted."""
    return bool(
        user and getattr(user, "is_authenticated", False) and user.is_superuser
    )


def can_delete_model(user, model_name):
    """Deletion rules for admin-managed domain models."""
    if not is_staff_member(user):
        return False
    if model_name in SUPERUSER_ONLY_DELETE:
        return bool(user.is_superuser)
    app_label = MODEL_APP_LABELS[model_name]
    return has_perm(user, f"{app_label}.delete_{model_name}")


def _crud_capabilities(user, app_label, model_name):
    return {
        "view": has_perm(user, f"{app_label}.view_{model_name}"),
        "add": has_perm(user, f"{app_label}.add_{model_name}"),
        "change": has_perm(user, f"{app_label}.change_{model_name}"),
        "delete": can_delete_model(user, model_name),
    }


def capabilities(user):
    """UI capability map. The API re-checks every permission server-side."""
    is_superuser = bool(user and getattr(user, "is_superuser", False))
    return {
        "dashboard": is_staff_member(user),
        "dashboardRevenue": is_superuser,
        "books": _crud_capabilities(user, "catalog", "book"),
        "bookImportFields": is_superuser,
        "authors": _crud_capabilities(user, "catalog", "author"),
        "categories": _crud_capabilities(user, "catalog", "category"),
        "publishers": _crud_capabilities(user, "catalog", "publisher"),
        "orders": _crud_capabilities(user, "orders", "order"),
        "reviews": _crud_capabilities(user, "reviews", "review"),
        "helpfulVotes": {
            "view": has_perm(user, "reviews.view_reviewhelpfulvote"),
        },
        "accounts": accounts_allowed(user),
    }
