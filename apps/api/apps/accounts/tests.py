"""Tests for Google OAuth sign-in (apps/accounts/google.py).

Google's own endpoints are mocked throughout: these tests cover our side of
the flow — state handling, account-linking rules, and redirects — not Google's.
"""

from unittest import mock
from urllib.parse import parse_qs, urlparse

from django.contrib import admin
from django.contrib.auth.models import Permission
from django.test import RequestFactory, TestCase, override_settings

from apps.accounts import google as g
from apps.accounts.models import Address, User

GOOGLE_SETTINGS = {
    "GOOGLE_CLIENT_ID": "test-client-id.apps.googleusercontent.com",
    "GOOGLE_CLIENT_SECRET": "test-client-secret",
    "GOOGLE_REDIRECT_URI": "http://localhost:5174/api/auth/google/callback/",
    "GOOGLE_POST_LOGIN_REDIRECT": "http://localhost:5174/",
}

VERIFIED_PROFILE = {
    "sub": "10783518a4b0f6c1d2e3f4a5",
    "email": "reader@example.com",
    "email_verified": True,
    "given_name": "Ada",
    "family_name": "Lovelace",
}

LOGIN = "/api/auth/google/login/"
CALLBACK = "/api/auth/google/callback/"
STATUS = "/api/auth/google/status/"


@override_settings(**GOOGLE_SETTINGS)
class GoogleStatusTests(TestCase):
    def test_reports_configured(self):
        self.assertTrue(self.client.get(STATUS).json()["configured"])

    def test_reports_unconfigured(self):
        with self.settings(GOOGLE_CLIENT_SECRET=""):
            self.assertFalse(self.client.get(STATUS).json()["configured"])


@override_settings(**GOOGLE_SETTINGS)
class GoogleLoginTests(TestCase):
    def test_redirects_to_google_with_required_params(self):
        response = self.client.get(LOGIN)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith(g.AUTHORIZE_URL))
        query = parse_qs(urlparse(response["Location"]).query)
        self.assertEqual(query["client_id"], [GOOGLE_SETTINGS["GOOGLE_CLIENT_ID"]])
        self.assertEqual(
            query["redirect_uri"], [GOOGLE_SETTINGS["GOOGLE_REDIRECT_URI"]]
        )
        self.assertEqual(query["response_type"], ["code"])
        self.assertIn("email", query["scope"][0].split())
        self.assertTrue(query["state"])

    def test_state_is_stored_in_the_session(self):
        response = self.client.get(LOGIN)
        query = parse_qs(urlparse(response["Location"]).query)
        self.assertEqual(
            self.client.session[g.STATE_SESSION_KEY], query["state"][0]
        )

    def test_unconfigured_redirects_home_with_an_error(self):
        with self.settings(GOOGLE_CLIENT_SECRET=""):
            response = self.client.get(LOGIN)
        self.assertIn("auth_error=", response["Location"])


@override_settings(**GOOGLE_SETTINGS)
class GoogleCallbackTests(TestCase):
    def _start(self):
        self.client.get(LOGIN)
        return self.client.session[g.STATE_SESSION_KEY]

    def _callback(self, state, profile=VERIFIED_PROFILE, post_error=None):
        token_patch = (
            mock.patch.object(g, "_post", side_effect=post_error)
            if post_error
            else mock.patch.object(g, "_post", return_value={"access_token": "tok"})
        )
        with token_patch, mock.patch.object(g, "_get_userinfo", return_value=profile):
            return self.client.get(f"{CALLBACK}?code=abc&state={state}")

    def test_rejects_a_missing_state(self):
        response = self.client.get(f"{CALLBACK}?code=abc")
        self.assertIn("auth_error=", response["Location"])

    def test_rejects_a_mismatched_state(self):
        self._start()
        response = self.client.get(f"{CALLBACK}?code=abc&state=not-the-state")
        self.assertIn("auth_error=", response["Location"])

    def test_state_is_single_use(self):
        state = self._start()
        self.assertNotIn("auth_error", self._callback(state)["Location"])
        # Replaying the same code+state must not sign anyone in again.
        self.assertIn("auth_error=", self._callback(state)["Location"])

    def test_creates_an_account_and_signs_it_in(self):
        state = self._start()
        response = self._callback(state)
        self.assertEqual(response["Location"], "http://localhost:5174/?auth=google")

        user = User.objects.get(email="reader@example.com")
        self.assertEqual(user.google_id, VERIFIED_PROFILE["sub"])
        self.assertEqual(user.first_name, "Ada")
        self.assertEqual(user.last_name, "Lovelace")
        # Google is the credential here, so no password is stored.
        self.assertFalse(user.has_usable_password())

        me = self.client.get("/api/auth/me/").json()["user"]
        self.assertEqual(me["email"], "reader@example.com")

    def test_links_an_existing_account_when_google_verified_the_email(self):
        existing = User.objects.create_user(
            username="ada", email="reader@example.com", password="pw12345!"
        )
        state = self._start()
        self._callback(state)

        existing.refresh_from_db()
        self.assertEqual(existing.google_id, VERIFIED_PROFILE["sub"])
        self.assertEqual(User.objects.filter(email="reader@example.com").count(), 1)

    def test_does_not_link_an_unverified_email(self):
        """An unverified address is not proof of ownership, so no takeover."""
        existing = User.objects.create_user(
            username="ada", email="reader@example.com", password="pw12345!"
        )
        profile = dict(VERIFIED_PROFILE, email_verified=False, sub="another-google-id")
        state = self._start()
        self._callback(state, profile=profile)

        existing.refresh_from_db()
        self.assertIsNone(existing.google_id)
        self.assertEqual(User.objects.filter(email="reader@example.com").count(), 2)

    def test_reuses_the_account_on_a_second_google_login(self):
        state = self._start()
        self._callback(state)
        self._callback(self._start())
        self.assertEqual(User.objects.filter(email="reader@example.com").count(), 1)

    def test_google_cancel_is_reported(self):
        response = self.client.get(f"{CALLBACK}?error=access_denied")
        self.assertIn("auth_error=", response["Location"])

    def test_token_exchange_failure_is_contained(self):
        state = self._start()
        response = self._callback(state, post_error=g.GoogleAuthError("boom"))
        self.assertIn("auth_error=", response["Location"])
        self.assertEqual(User.objects.count(), 0)

    def test_redirect_target_is_not_attacker_controlled(self):
        """A hostile redirect_uri in the callback must not steer the browser."""
        response = self.client.get(
            f"{CALLBACK}?error=x&redirect_uri=https://evil.example"
        )
        self.assertTrue(response["Location"].startswith("http://localhost:5174/"))


class AdminPiiGuardTests(TestCase):
    def test_accounts_admin_is_superuser_only(self):
        staff = User.objects.create_user(
            username="ops", email="ops@example.com", password="secret12345",
            is_staff=True,
        )
        staff.user_permissions.add(
            *Permission.objects.filter(content_type__app_label="accounts")
        )
        superuser = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="secret12345"
        )
        request = RequestFactory().get("/admin/")
        request.user = staff
        for model in (User, Address):
            model_admin = admin.site._registry[model]
            self.assertFalse(model_admin.has_module_permission(request))
            self.assertFalse(model_admin.has_view_permission(request))
            self.assertFalse(model_admin.has_change_permission(request))
        request.user = superuser
        self.assertTrue(admin.site._registry[User].has_module_permission(request))

