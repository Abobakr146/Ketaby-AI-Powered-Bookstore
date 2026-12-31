"""JSON error handling and staff-only access for the admin REST API."""

import json
from functools import wraps

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, JsonResponse

from apps.core.admin_policy import is_staff_member


class ApiError(Exception):
    """Structured error rendered as JSON by the API decorators."""

    def __init__(self, message, *, status=400, fields=None, code=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.fields = fields
        self.code = code


def error_response(message, *, status=400, fields=None, code=None):
    payload = {"error": message}
    if fields:
        payload["fields"] = fields
    if code:
        payload["code"] = code
    return JsonResponse(payload, status=status)


def read_json(request):
    """Parse a JSON object request body or raise ApiError(400)."""
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ApiError("Invalid JSON body.") from None
    if not isinstance(data, dict):
        raise ApiError("Request body must be a JSON object.")
    return data


def _validation_error_payload(exc):
    if hasattr(exc, "message_dict"):
        fields = {key: list(values) for key, values in exc.message_dict.items()}
        return "Please correct the errors below.", fields
    messages = list(exc.messages) if hasattr(exc, "messages") else [str(exc)]
    return "; ".join(messages), None


def _run(view, request, args, kwargs):
    try:
        return view(request, *args, **kwargs)
    except ApiError as exc:
        return error_response(
            exc.message, status=exc.status, fields=exc.fields, code=exc.code
        )
    except PermissionDenied as exc:
        return error_response(
            str(exc) or "Permission denied.", status=403, code="forbidden"
        )
    except ValidationError as exc:
        message, fields = _validation_error_payload(exc)
        return error_response(
            message, status=400, fields=fields, code="validation_error"
        )
    except Http404:
        return error_response("Not found.", status=404, code="not_found")


def api_view(view):
    """Render ApiError/ValidationError/PermissionDenied as JSON. No auth check."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        return _run(view, request, args, kwargs)

    return wrapper


def staff_api(view):
    """Require an authenticated, active staff user before running the view."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = getattr(request, "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return error_response(
                "Authentication required.", status=401, code="unauthenticated"
            )
        if not is_staff_member(user):
            return error_response(
                "Staff access required.", status=403, code="not_staff"
            )
        return _run(view, request, args, kwargs)

    return wrapper
