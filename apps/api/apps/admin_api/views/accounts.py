"""Superuser-only staff API for user accounts and addresses (PII)."""

from django.contrib.admin.models import CHANGE
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods

from apps.accounts.models import Address, User
from apps.core.admin_policy import accounts_allowed
from apps.core.admin_utils import log_model_action

from ..decorators import ApiError, read_json, staff_api
from ..serializers import (
    get_page_params,
    iso,
    paged_payload,
    paginate_list,
    parse_bool_query,
)


def _require_superuser(request, message="Only superusers can manage accounts."):
    if not accounts_allowed(request.user):
        raise PermissionDenied(message)


# --- Users -----------------------------------------------------------------


def serialize_account(user):
    return {
        "id": str(user.pk),
        "username": user.username,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "isStaff": bool(user.is_staff),
        "isActive": bool(user.is_active),
        "isSuperuser": bool(user.is_superuser),
        "dateJoined": iso(user.date_joined),
        "groups": [
            {"id": group.pk, "name": group.name} for group in user.groups.all()
        ],
    }


@staff_api
@require_GET
def users_collection(request):
    _require_superuser(request)
    qs = User.objects.prefetch_related("groups").order_by("-date_joined", "username")
    search = (request.GET.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
        )
    is_staff = parse_bool_query(request.GET.get("is_staff"), "is_staff")
    if is_staff is not None:
        qs = qs.filter(is_staff=is_staff)
    is_active = parse_bool_query(request.GET.get("is_active"), "is_active")
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    page, page_size = get_page_params(request)
    rows, count, total_pages = paginate_list(qs, page, page_size)
    return JsonResponse(
        paged_payload(
            [serialize_account(user) for user in rows],
            count=count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
    )


@staff_api
@require_http_methods(["GET", "PATCH"])
def user_detail(request, pk):
    _require_superuser(request)
    user = get_object_or_404(
        User.objects.prefetch_related("groups"), pk=pk
    )
    if request.method == "GET":
        return JsonResponse(
            {
                "user": serialize_account(user),
                "groups": [
                    {"id": group.pk, "name": group.name}
                    for group in Group.objects.order_by("name")
                ],
            }
        )

    data = read_json(request)
    errors = {}
    updates = {}
    group_ids = None

    def clean_text(key, field_name, raw, *, required=False):
        field = User._meta.get_field(field_name)
        if raw is None:
            raw = ""
        raw = str(raw).strip()
        if required and not raw:
            errors.setdefault(key, []).append("This field is required.")
            return None
        try:
            return field.clean(raw, user)
        except ValidationError as exc:
            errors.setdefault(key, []).extend(exc.messages)
            return None

    if "email" in data:
        email = clean_text("email", "email", data.get("email"))
        if email is not None:
            updates["email"] = email
    if "firstName" in data:
        value = clean_text("firstName", "first_name", data.get("firstName"))
        if value is not None:
            updates["first_name"] = value
    if "lastName" in data:
        value = clean_text("lastName", "last_name", data.get("lastName"))
        if value is not None:
            updates["last_name"] = value
    for key, field_name in (
        ("isActive", "is_active"),
        ("isStaff", "is_staff"),
        ("isSuperuser", "is_superuser"),
    ):
        if key in data:
            raw = data.get(key)
            if not isinstance(raw, bool):
                errors.setdefault(key, []).append("Expected true or false.")
            else:
                updates[field_name] = raw

    if "groupIds" in data:
        raw_ids = data.get("groupIds")
        if not isinstance(raw_ids, list):
            errors.setdefault("groupIds", []).append("Expected a list of group ids.")
        else:
            try:
                parsed_ids = []
                for raw in raw_ids:
                    if isinstance(raw, bool):
                        raise ValueError
                    parsed_ids.append(int(raw))
            except (TypeError, ValueError):
                errors.setdefault("groupIds", []).append(
                    "Expected a list of group ids."
                )
            else:
                groups = list(Group.objects.filter(pk__in=parsed_ids))
                if len({group.pk for group in groups}) != len(set(parsed_ids)):
                    errors.setdefault("groupIds", []).append(
                        "One or more groups do not exist."
                    )
                else:
                    group_ids = groups

    # Self-lockout guard: an admin cannot remove their own admin access.
    if user.pk == request.user.pk:
        for key, field_name, label in (
            ("isActive", "is_active", "deactivate your own account"),
            ("isStaff", "is_staff", "remove your own staff access"),
            ("isSuperuser", "is_superuser", "remove your own superuser access"),
        ):
            if field_name in updates and not updates[field_name]:
                errors.setdefault(key, []).append(
                    f"You cannot {label}."
                )

    # Never allow removing the last active superuser.
    would_lose_superuser = user.is_active and user.is_superuser and (
        updates.get("is_active", True) is False
        or updates.get("is_superuser", True) is False
    )
    if would_lose_superuser:
        other_active_superusers = (
            User.objects.filter(is_superuser=True, is_active=True)
            .exclude(pk=user.pk)
            .exists()
        )
        if not other_active_superusers:
            errors.setdefault("isSuperuser", []).append(
                "At least one active superuser must remain."
            )

    if errors:
        raise ApiError("Please correct the errors below.", fields=errors)

    for field_name, value in updates.items():
        setattr(user, field_name, value)
    if updates:
        user.save(update_fields=list(updates.keys()))
    if group_ids is not None:
        user.groups.set(group_ids)
    if updates or group_ids is not None:
        log_model_action(request, user, CHANGE, "Changed via admin API.")
    user = User.objects.prefetch_related("groups").get(pk=user.pk)
    return JsonResponse({"user": serialize_account(user)})


# --- Addresses -------------------------------------------------------------


def serialize_address(address):
    country = address.country
    user = address.user
    return {
        "id": str(address.pk),
        "user": {
            "id": str(user.pk),
            "username": user.username,
            "email": user.email,
        },
        "label": address.label,
        "street": address.street,
        "city": address.city,
        "state": address.state,
        "postalCode": address.postal_code,
        "country": str(country),
        "countryName": getattr(country, "name", str(country)),
        "isDefault": bool(address.is_default),
        "createdAt": iso(address.created_at),
        "updatedAt": iso(address.updated_at),
    }


@staff_api
@require_http_methods(["GET", "POST"])
def addresses_collection(request):
    _require_superuser(request)
    if request.method == "GET":
        qs = Address.objects.select_related("user").order_by("-created_at", "-id")
        search = (request.GET.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(street__icontains=search)
                | Q(city__icontains=search)
                | Q(label__icontains=search)
                | Q(user__username__icontains=search)
                | Q(user__email__icontains=search)
            )
        page, page_size = get_page_params(request)
        rows, count, total_pages = paginate_list(qs, page, page_size)
        return JsonResponse(
            paged_payload(
                [serialize_address(address) for address in rows],
                count=count,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
            )
        )

    return _save_address(request, read_json(request), instance=None)


@staff_api
@require_http_methods(["GET", "PATCH", "DELETE"])
def address_detail(request, pk):
    _require_superuser(request)
    address = get_object_or_404(
        Address.objects.select_related("user"), pk=pk
    )
    if request.method == "GET":
        return JsonResponse({"address": serialize_address(address)})
    if request.method == "PATCH":
        return _save_address(request, read_json(request), instance=address)
    address.delete()
    return JsonResponse({"ok": True})


def _save_address(request, data, *, instance):
    is_create = instance is None
    errors = {}
    values = {}

    if "userId" in data or is_create:
        raw = data.get("userId")
        if raw in (None, ""):
            errors.setdefault("userId", []).append("Select a user.")
        else:
            try:
                user = User.objects.get(pk=raw)
            except (User.DoesNotExist, ValidationError, ValueError, TypeError):
                errors.setdefault("userId", []).append("Select a valid user.")
            else:
                values["user_id"] = user.pk

    field_map = (
        ("label", "label", False),
        ("street", "street", True),
        ("city", "city", True),
        ("state", "state", False),
        ("postalCode", "postal_code", True),
        ("country", "country", True),
    )
    for key, field_name, required in field_map:
        if key not in data:
            if is_create and required:
                errors.setdefault(key, []).append("This field is required.")
            continue
        raw = data.get(key)
        if raw is None:
            raw = ""
        raw = str(raw).strip()
        if required and not raw:
            errors.setdefault(key, []).append("This field is required.")
            continue
        if key == "country":
            raw = raw.upper()
        model_field = Address._meta.get_field(field_name)
        try:
            values[field_name] = model_field.clean(raw, instance)
        except ValidationError as exc:
            errors.setdefault(key, []).extend(exc.messages)

    if "isDefault" in data:
        raw = data.get("isDefault")
        if not isinstance(raw, bool):
            errors.setdefault("isDefault", []).append("Expected true or false.")
        else:
            values["is_default"] = raw

    if errors:
        raise ApiError("Please correct the errors below.", fields=errors)

    with transaction.atomic():
        if is_create:
            address = Address.objects.create(**values)
        else:
            address = instance
            for field_name, value in values.items():
                setattr(address, field_name, value)
            address.save()
        if address.is_default:
            Address.objects.filter(user_id=address.user_id).exclude(
                pk=address.pk
            ).update(is_default=False)
    address = Address.objects.select_related("user").get(pk=address.pk)
    return JsonResponse(
        {"address": serialize_address(address)}, status=201 if is_create else 200
    )
