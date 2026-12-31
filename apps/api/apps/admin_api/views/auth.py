"""Staff session auth endpoints for the React admin."""

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import User
from apps.core.admin_dashboard import get_nav_counts
from apps.core.admin_policy import capabilities, is_staff_member

from ..decorators import ApiError, api_view, read_json, staff_api


def serialize_user(user):
    return {
        "id": str(user.pk),
        "username": user.username,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "isStaff": bool(user.is_staff),
        "isSuperuser": bool(user.is_superuser),
    }


def me_payload(user):
    counts = get_nav_counts()
    return {
        "user": serialize_user(user),
        "capabilities": capabilities(user),
        "navCounts": {
            "pendingReviews": counts["pending_reviews"],
            "lowStock": counts["low_stock"],
        },
    }


@api_view
@require_POST
def login_view(request):
    data = read_json(request)
    identifier = str(
        data.get("identifier") or data.get("email") or data.get("username") or ""
    ).strip()
    password = data.get("password") or ""
    if not identifier or not password:
        raise ApiError("Email/username and password are required.")

    user = authenticate(request, username=identifier, password=password)
    if user is None and "@" in identifier:
        account = User.objects.filter(email__iexact=identifier).first()
        if account:
            user = authenticate(
                request, username=account.username, password=password
            )
    if user is None:
        raise ApiError(
            "Invalid email/username or password.",
            status=401,
            code="invalid_credentials",
        )
    if not is_staff_member(user):
        # Do not establish a session for non-staff accounts.
        raise ApiError(
            "This account does not have admin access.",
            status=403,
            code="not_staff",
        )
    login(request, user)
    return JsonResponse(me_payload(user))


@api_view
@require_POST
def logout_view(request):
    logout(request)
    return JsonResponse({"ok": True})


@staff_api
@require_GET
def me_view(request):
    return JsonResponse(me_payload(request.user))
