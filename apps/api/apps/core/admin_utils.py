"""Small shared helpers for custom Django admin actions and audit logs."""

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType


def log_model_action(request, obj, action_flag, message=""):
    """Record one LogEntry for create/change/delete of a single object."""
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    return LogEntry.objects.log_action(
        user_id=user.pk,
        content_type_id=ContentType.objects.get_for_model(obj.__class__).pk,
        object_id=str(obj.pk),
        object_repr=str(obj)[:200],
        action_flag=action_flag,
        change_message=message,
    )


def log_bulk_action(request, model, queryset, action_label, details=""):
    """Record one django_admin_log entry describing a bulk action.

    Uses Django's built-in LogEntry so admin actions stay auditable without a
    new table or third-party dependency.
    """
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    ids = list(queryset.values_list("pk", flat=True)[:50])
    object_id = ",".join(str(pk) for pk in ids)
    if queryset.count() > len(ids):
        object_id += ",..."
    message = f"{action_label} ({queryset.count()} objects)"
    if details:
        message += f": {details}"
    return LogEntry.objects.log_action(
        user_id=user.pk,
        content_type_id=ContentType.objects.get_for_model(model).pk,
        object_id=object_id,
        object_repr=f"{model._meta.verbose_name_plural} bulk action",
        action_flag=CHANGE,
        change_message=message,
    )
