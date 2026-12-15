from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def csrf_cookie(request):
    """Sets the csrftoken cookie so the SPA can send X-CSRFToken on POSTs."""
    return JsonResponse({"ok": True})


def health(request):
    from apps.catalog.models import Book

    return JsonResponse(
        {
            "status": "ok",
            "publishedBooks": Book.objects.filter(status="published").count(),
        }
    )
