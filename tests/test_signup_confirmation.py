"""Signup callbacks open the welcome page only after Supabase verifies the code."""

from base64 import urlsafe_b64encode
from hashlib import sha256
from pathlib import Path
import sys
from time import time
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from streamlit.testing.v1 import AppTest


APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))
from auth import INVALID_SIGNUP_LINK, SESSION_KEY, SIGNUP_QUERY, SupabaseAuth


class SignupConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.auth = SupabaseAuth(
            "https://example.supabase.co", "sb_publishable_test",
            redirect_url="https://solarcast.example/dashboard/",
        )

    def test_confirmed_signup_opens_welcome_in_a_new_session(self):
        account = {"id": "new-user", "email": "test@example.com"}
        session = {
            "user": account, "access_token": "confirmation-access",
            "refresh_token": "confirmation-refresh", "expires_at": int(time()) + 3600,
        }
        with patch.object(self.auth, "_request", side_effect=[
            Mock(status_code=200, json=Mock(return_value=account)),
            Mock(status_code=200, json=Mock(return_value=session)),
            Mock(status_code=204),
        ]) as request, patch("auth.configured_auth", return_value=self.auth):
            self.assertIsNone(self.auth.sign_up(account["email"], "test-password"))
            signup = request.call_args
            redirect = urlsplit(signup.kwargs["params"]["redirect_to"])
            self.assertEqual(redirect.path, "/dashboard/")
            app = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=20)
            app.query_params.update(parse_qs(redirect.query))
            app.query_params["code"] = "confirmation-code"
            app.run()

            self.assertFalse(app.exception)
            self.assertFalse(app.query_params)
            self.assertNotIn(SESSION_KEY, app.session_state)
            markup = next(element.proto.body for element in app.get("html")
                          if 'id="sc-welcome-title"' in element.proto.body)
            self.assertIn(">Welcome</h1>", markup)
            self.assertIn('href="?">Continue to sign in</a>', markup)
            exchange, logout = request.call_args_list[1:]
            self.assertEqual(exchange.kwargs["params"], {"grant_type": "pkce"})
            verifier = exchange.kwargs["payload"]["code_verifier"]
            challenge = urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
            self.assertEqual(signup.kwargs["payload"]["code_challenge"], challenge)
            self.assertEqual(logout.kwargs["access_token"], "confirmation-access")

            app.run()
            self.assertEqual(request.call_count, 3)

    def test_rejected_confirmation_returns_to_sign_in(self):
        with patch.object(self.auth, "_request", return_value=Mock(status_code=400)) as request, patch(
            "auth.configured_auth", return_value=self.auth,
        ):
            app = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=20)
            app.query_params[SIGNUP_QUERY] = "a" * 43
            app.query_params["code"] = "expired-code"
            app.run()

        self.assertFalse(app.exception)
        self.assertFalse(app.query_params)
        self.assertEqual(app.title[0].value, "Sign in")
        self.assertIn(INVALID_SIGNUP_LINK, [warning.value for warning in app.warning])
        request.assert_called_once()
