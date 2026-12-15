import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import User


def _parsed_preferences(user):
    try:
        parsed = json.loads(user.preferences or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _user_payload(user):
    return {
        "id": str(user.pk),
        "username": user.username,
        "email": user.email,
        "firstName": user.first_name,
        "lastName": user.last_name,
        "dateJoined": user.date_joined.isoformat() if user.date_joined else None,
        "preferences": _parsed_preferences(user),
    }


def _json_body(request):
    try:
        return json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return {}


@csrf_exempt
@require_POST
def register(request):
    data = _json_body(request)
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    if not email or not password:
        return JsonResponse(
            {"error": "email and password are required."}, status=400
        )
    if not username:
        # The storefront signup form collects email only; derive the username.
        base = email.split("@")[0] or "reader"
        username = base
        suffix = 2
        while User.objects.filter(username=username).exists():
            username = f"{base}{suffix}"
            suffix += 1
    if User.objects.filter(username=username).exists():
        return JsonResponse({"error": "That username is taken."}, status=400)
    if email and User.objects.filter(email=email).exists():
        return JsonResponse(
            {"error": "An account with that email already exists."}, status=400
        )
    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=(data.get("firstName") or "").strip(),
        last_name=(data.get("lastName") or "").strip(),
    )
    # Derive a display username from the email when only an email was given.
    login(request, user)
    return JsonResponse({"user": _user_payload(user)}, status=201)


@csrf_exempt
@require_POST
def signin(request):
    data = _json_body(request)
    identifier = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""
    user = authenticate(request, username=identifier, password=password)
    if user is None and "@" in identifier:
        account = User.objects.filter(email=identifier).first()
        if account:
            user = authenticate(request, username=account.username, password=password)
    if user is None:
        return JsonResponse({"error": "Invalid email/username or password."}, status=401)
    login(request, user)
    return JsonResponse({"user": _user_payload(user)})


@csrf_exempt
@require_POST
def signout(request):
    logout(request)
    return JsonResponse({"ok": True})


@require_GET
def me(request):
    if not request.user.is_authenticated:
        return JsonResponse({"user": None})
    return JsonResponse({"user": _user_payload(request.user)})
