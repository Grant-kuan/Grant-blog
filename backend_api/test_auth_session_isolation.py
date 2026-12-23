import json
from contextlib import ExitStack, nullcontext
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.signed_cookies import SessionStore
from django.test import RequestFactory, SimpleTestCase

from backend_api import views
from home import api as home_api
from home.site_auth import site_user


class ApiAuthSessionIsolationTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = get_user_model()(id=42, username="ledger_user")
        self.user.backend = "django.contrib.auth.backends.ModelBackend"

    def request_with_site_session(self, path, payload):
        request = self.factory.post(
            path,
            data=json.dumps(payload),
            content_type="application/json",
        )
        request.session = SessionStore()
        request.session["site_login"] = True
        return request

    def assert_site_session_preserved(self, request):
        self.assertEqual(dict(request.session.items()), {"site_login": True})

    def test_login_preserves_existing_site_session(self):
        request = self.request_with_site_session(
            "/api/v1/auth/login/",
            {
                "username": "ledger_user",
                "password": "test-password",
                "captcha": "123456",
                "challengeId": "challenge",
            },
        )
        with ExitStack() as stack:
            stack.enter_context(
                patch.object(views, "_verify_login_captcha", return_value=(True, ""))
            )
            stack.enter_context(patch.object(views, "authenticate", return_value=self.user))
            stack.enter_context(
                patch.object(views, "create_api_token", return_value="ledger-token")
            )
            stack.enter_context(patch.object(views, "sync_frontend_user"))
            stack.enter_context(
                patch.object(views, "account_payload", return_value={"id": 42})
            )
            response = views.login(request)

        self.assertEqual(response.status_code, 200)
        self.assert_site_session_preserved(request)

    def test_registration_preserves_existing_site_session(self):
        request = self.request_with_site_session(
            "/api/v1/auth/register/",
            {
                "username": "ledger_user",
                "password": "test-password",
            },
        )
        with ExitStack() as stack:
            filter_users = stack.enter_context(patch.object(views.User.objects, "filter"))
            stack.enter_context(
                patch.object(views.User.objects, "create_user", return_value=self.user)
            )
            stack.enter_context(patch.object(views.Account.objects, "create"))
            stack.enter_context(
                patch.object(views.transaction, "atomic", return_value=nullcontext())
            )
            stack.enter_context(
                patch.object(views, "_verify_register_captcha", return_value=(True, ""))
            )
            stack.enter_context(
                patch.object(views, "create_api_token", return_value="ledger-token")
            )
            stack.enter_context(patch.object(views, "sync_frontend_user"))
            stack.enter_context(
                patch.object(views, "account_payload", return_value={"id": 42})
            )
            filter_users.return_value.exists.return_value = False
            response = views.register(request)

        self.assertEqual(response.status_code, 201)
        self.assert_site_session_preserved(request)

    def test_tab_scoped_site_auth_ignores_shared_cookie_session(self):
        request = self.factory.get("/", HTTP_X_AUTH_SCOPE="tab")
        request.user = self.user
        request.session = SessionStore()
        request.session["site_login"] = True

        with patch("home.site_auth._token_user", return_value=None) as token_user:
            self.assertIsNone(site_user(request))

        token_user.assert_called_once_with(request)

    def test_tab_scoped_logout_revokes_only_the_presented_token(self):
        request = self.factory.post(
            "/api/auth/logout/",
            HTTP_X_AUTH_SCOPE="tab",
            HTTP_AUTHORIZATION="Token tab-token",
        )
        with patch("backend_api.models.ApiToken.objects.filter") as filter_tokens:
            with patch.object(home_api, "auth_logout") as cookie_logout:
                response = home_api.logout_api(request)

        self.assertEqual(response.status_code, 200)
        filter_tokens.assert_called_once_with(key="tab-token")
        filter_tokens.return_value.delete.assert_called_once_with()
        cookie_logout.assert_not_called()
