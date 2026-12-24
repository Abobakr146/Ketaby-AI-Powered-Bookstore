"""Google OAuth 2.0 sign-in (Authorization Code flow).

Deliberately dependency-free: the code exchange and the profile lookup talk to
Google's HTTPS endpoints with :mod:`urllib.request`, so this adds nothing to
``requirements.txt``.

Why the access token rather than the ID token
---------------------------------------------
Verifying Google's ``id_token`` means checking an RS256 JWT signature, which
needs an RSA/crypto library that this project does not depend on. Instead we
exchange the authorization code for an access token and immediately call
Google's own OpenID Connect userinfo endpoint with it. The profile then comes
from Google over TLS, proven by a token Google issued to *this* client (the
exchange authenticates us with ``client_secret``), so it is trustworthy without
doing signature verification locally.

Security properties that matter here, and where they live
---------------------------------------------------------
* ``state`` — random, stored server-side in the session, compared with
  ``secrets.compare_digest``, and popped so it is single-use. This is the CSRF
  defence for the callback.
* Account linking — an existing account is only matched by email when Google
  reports ``email_verified``. Otherwise a Google account claiming an
  unverified address could take over a password-only account.
* No open redirect — the post-login target is the configured
  ``GOOGLE_POST_LOGIN_REDIRECT``, never anything from the request.
"""

import json
import secrets
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.contrib.auth import login

from apps.accounts.models import User

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

STATE_SESSION_KEY = "google_oauth_state"
_HTTP_TIMEOUT = 10  # seconds


class GoogleAuthError(Exception):
    """A recoverable failure during the Google round trip."""


def missing_config():
    """Return a human-readable reason Google sign-in is unavailable, else None."""
    missing = [
        name
        for name, value in (
            ("GOOGLE_CLIENT_ID", settings.GOOGLE_CLIENT_ID),
            ("GOOGLE_CLIENT_SECRET", settings.GOOGLE_CLIENT_SECRET),
        )
        if not value
    ]
    if missing:
        return (
            "Google sign-in is not configured yet. Add "
            + " and ".join(missing)
            + " to apps/api/.env."
        )
    return None


def _frontend_redirect(error=None):
    """Send the browser back to the SPA with an optional error reason.

    Only the configured origin is used, so a crafted ``redirect_uri`` or
    ``state`` in the callback cannot turn this into an open redirect.
    """
    target = settings.GOOGLE_POST_LOGIN_REDIRECT
    query = "auth_error=" + urllib.parse.quote(error) if error else "auth=google"
    separator = "&" if "?" in target else "?"
    return _redirect(f"{target}{separator}{query}")


def _redirect(url):
    from django.http import HttpResponseRedirect

    return HttpResponseRedirect(url)


def _post(url, payload):
    """POST form-encoded data and return the decoded JSON response."""
    data = urllib.parse.urlencode(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Accept": "application/json", "User-Agent": "ketaby-bookstore"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=_HTTP_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise GoogleAuthError(f"Google rejected the token exchange ({exc.code}): {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GoogleAuthError(f"Could not reach Google: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise GoogleAuthError("Google returned an unreadable response.") from exc


def _get_userinfo(access_token):
    request = urllib.request.Request(
        USERINFO_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
            "User-Agent": "ketaby-bookstore",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=_HTTP_TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise GoogleAuthError(f"Google refused the access token ({exc.code}).") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GoogleAuthError(f"Could not reach Google: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise GoogleAuthError("Google returned an unreadable profile.") from exc


def _derive_username(email):
    """Pick an unused username, mirroring the email-only signup flow."""
    base = (email.split("@")[0] if email else "") or "reader"
    username = base
    suffix = 2
    while User.objects.filter(username=username).exists():
        username = f"{base}{suffix}"
        suffix += 1
    return username


def _upsert_user(profile):
    """Find or create the local account for a verified Google profile.

    Returns ``(user, created)``. Raises :class:`GoogleAuthError` when Google
    supplies no usable email.
    """
    email = (profile.get("email") or "").strip()
    google_id = profile.get("sub")
    if not email or not google_id:
        raise GoogleAuthError(
            "Google did not return an email address for this account."
        )

    user = User.objects.filter(google_id=google_id).first()
    if user:
        # Keep the local copy in step with changes made in the Google account.
        changed = False
        if profile.get("given_name") and user.first_name != profile["given_name"]:
            user.first_name = profile["given_name"]
            changed = True
        if profile.get("family_name") and user.last_name != profile["family_name"]:
            user.last_name = profile["family_name"]
            changed = True
        if changed:
            user.save(update_fields=["first_name", "last_name"])
        return user, False

    # Only link to an existing password account when Google has actually
    # verified the address; an unverified email is not proof of ownership.
    if profile.get("email_verified"):
        existing = User.objects.filter(email__iexact=email).first()
        if existing:
            if not existing.google_id:
                existing.google_id = google_id
                existing.save(update_fields=["google_id"])
            return existing, False

    user = User.objects.create_user(
        username=_derive_username(email),
        email=email,
        first_name=profile.get("given_name") or "",
        last_name=profile.get("family_name") or "",
    )
    # Google is the credential for this account: never store a real password.
    user.set_unusable_password()
    user.google_id = google_id
    user.save(update_fields=["google_id", "password"])
    return user, True


def google_status(request):
    """Tell the SPA whether Google sign-in can work, so the button can say so
    up front instead of navigating away and coming back with an error."""
    from django.http import JsonResponse

    return JsonResponse({"configured": missing_config() is None})


def google_login(request):
    """Start the flow: stash a single-use state and bounce to Google."""
    error = missing_config()
    if error:
        return _frontend_redirect(error=error)

    state = secrets.token_urlsafe(32)
    request.session[STATE_SESSION_KEY] = state
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    return _redirect(f"{AUTHORIZE_URL}?{urllib.parse.urlencode(params)}")


def google_callback(request):
    """Finish the flow: validate state, swap the code, sign the user in."""
    if request.GET.get("error"):
        return _frontend_redirect(error="Google sign-in was cancelled.")

    expected = request.session.pop(STATE_SESSION_KEY, None)
    state = request.GET.get("state") or ""
    code = request.GET.get("code") or ""

    if not expected or not state or not secrets.compare_digest(expected, state):
        return _frontend_redirect(
            error="That sign-in link is no longer valid. Please try again."
        )
    if not code:
        return _frontend_redirect(error="Google did not return a login code.")

    try:
        token = _post(
            TOKEN_URL,
            {
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        access_token = token.get("access_token")
        if not access_token:
            raise GoogleAuthError("Google did not return an access token.")
        profile = _get_userinfo(access_token)
        user, created = _upsert_user(profile)
    except GoogleAuthError as exc:
        return _frontend_redirect(error=str(exc))

    login(request, user)
    # The SPA re-reads the session from /api/auth/me/ on load, so no user
    # details travel in the URL.
    return _frontend_redirect()
