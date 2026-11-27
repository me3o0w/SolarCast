"""Exercise sign-in across new Streamlit connections for the same browser tab."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import auth


APP = """
import streamlit as st
from auth import render_sign_out, require_sign_in

client, session = require_sign_in()
st.title("Dashboard")
st.text(session.email)
render_sign_out(client, session)
"""


class BrowserSignInTests(unittest.TestCase):
    def setUp(self):
        self.handle = None
        self.clock = 1_000
        self.client = auth.SupabaseAuth(
            "https://example.supabase.co", "sb_publishable_test", redirect_url="http://localhost:8501",
        )
        self.session = auth.AuthSession("test@example.com", "first-access", "first-refresh", 2_000)
        for replacement in (
            patch.object(auth, "_browser_sessions", {}),
            patch.object(auth, "configured_auth", return_value=self.client),
            patch.object(auth, "render_browser_session", side_effect=self.browser_storage),
            patch.object(auth, "time", side_effect=lambda: self.clock),
        ):
            replacement.start()
            self.addCleanup(replacement.stop)

    def browser_storage(self, handle):
        if handle is not None:
            self.handle = handle or None
        return self.handle

    def sign_in(self):
        with patch.object(self.client, "sign_in", return_value=self.session) as sign_in:
            app = AppTest.from_string(APP).run()
            self.assertEqual(app.title[0].value, "Sign in")
            app.text_input[0].set_value(self.session.email)
            app.text_input[1].set_value("test-password")
            app.button[0].click().run()
            sign_in.assert_called_once_with(self.session.email, "test-password")
        self.assertFalse(app.exception)
        self.assertEqual(app.title[0].value, "Dashboard")
        self.assertRegex(self.handle, r"^[A-Za-z0-9_-]{43}$")
        return app

    def test_new_connection_restores_sign_in_and_logout_revokes_the_handle(self):
        self.sign_in()
        original_handle = self.handle
        with patch.object(self.client, "sign_out", side_effect=auth.AuthError("Unavailable")) as sign_out:
            refreshed = AppTest.from_string(APP).run()
            self.assertEqual(refreshed.title[0].value, "Dashboard")
            self.assertEqual(refreshed.text[0].value, self.session.email)
            refreshed.button(key="solar_sign_out").click().run()
            sign_out.assert_called_once_with(self.session)
        self.assertIsNone(self.handle)
        self.assertEqual(refreshed.title[0].value, "Sign in")
        self.handle = original_handle
        attempted_restore = AppTest.from_string(APP).run()
        self.assertFalse(attempted_restore.exception)
        self.assertEqual(attempted_restore.title[0].value, "Sign in")
        self.assertIsNone(self.handle)

    def test_expired_access_token_refreshes_and_temporary_errors_allow_retry(self):
        self.sign_in()
        self.clock = 2_001
        response = Mock(status_code=200, json=Mock(return_value={
            "user": {"email": self.session.email}, "access_token": "new-access",
            "refresh_token": "new-refresh", "expires_at": 3_000,
        }))
        with patch.object(self.client, "_request", side_effect=[Mock(status_code=503), response]) as request:
            app = AppTest.from_string(APP).run()
            self.assertEqual(app.title[0].value, "Sign in")
            self.assertTrue(self.handle)
            app.button(key="solar_retry_session").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.title[0].value, "Dashboard")
            self.assertEqual(app.session_state[auth.SESSION_KEY].refresh_token, "new-refresh")
            self.assertEqual(request.call_args.kwargs["payload"], {"refresh_token": "first-refresh"})

            refreshed = AppTest.from_string(APP).run()
            self.assertEqual(refreshed.session_state[auth.SESSION_KEY].access_token, "new-access")
            self.assertEqual(request.call_count, 2)

    def test_rejected_refresh_returns_to_sign_in_and_clears_the_handle(self):
        self.sign_in()
        self.clock = 2_001
        with patch.object(self.client, "_request", return_value=Mock(status_code=400)):
            refreshed = AppTest.from_string(APP).run()
        self.assertFalse(refreshed.exception)
        self.assertEqual(refreshed.title[0].value, "Sign in")
        self.assertIn("Your session ended. Please sign in again.", [item.value for item in refreshed.warning])
        self.assertIsNone(self.handle)
