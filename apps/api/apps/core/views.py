import json

from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_POST


@ensure_csrf_cookie
def csrf_cookie(request):
    """Sets the csrftoken cookie so the SPA can send X-CSRFToken on POSTs."""
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def newsletter_subscribe(request):
    """Store a newsletter signup. CSRF-exempt like the auth endpoints
    (dev SPA pattern; unauthenticated, low-risk write)."""
    from apps.core.models import NewsletterSubscriber

    try:
        data = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid request body."}, status=400)
    email = (data.get("email") or "").strip().lower()
    try:
        validate_email(email)
    except (ValidationError, ValueError):
        return JsonResponse(
            {"error": "Please enter a valid email address."}, status=400
        )
    _subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
    return JsonResponse(
        {"subscribed": True, "alreadySubscribed": not created},
        status=201 if created else 200,
    )


def health(request):
    from apps.catalog.models import Book

    return JsonResponse(
        {
            "status": "ok",
            "publishedBooks": Book.objects.filter(status="published").count(),
        }
    )
