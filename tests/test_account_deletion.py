"""Verify account deletion reauthenticates the owner and clears their sessions."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, call, patch

import requests
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import auth


USER_ID = "14beabc1-bf5d-471e-87dd-8237aaf9f77c"
OTHER_ID = "0f372325-04c1-4753-8bf4-fd909e3a9172"
PROJECT = "https://example.supabase.co"
APP = "from auth import render_profile, require_sign_in\nrender_profile(*require_sign_in())"


class AccountDeletionTests(unittest.TestCase):
    def setUp(self):
        self.client = auth.SupabaseAuth(
            PROJECT, "sb_publishable_test", redirect_url="http://localhost:8501", server_key="sb_secret_test",
        )
        self.session = auth.AuthSession(
            "owner@example.com", "owner-access", "owner-refresh", int(auth.time()) + 3600, user_id=USER_ID,
        )

    def test_managed_streamlit_secrets_enable_deletion_without_a_local_file(self):
        managed = {
            "supabase": {
                "url": PROJECT,
                "publishable_key": "sb_publishable_test",
                "secret_key": "sb_secret_test",
            },
        }
        with (
            patch.object(auth.st, "secrets", managed),
            patch.object(auth, "SECRETS_PATH", Mock(exists=Mock(return_value=False))),
            patch.object(auth, "os", Mock(environ={"SUPABASE_SECRET_KEY": ""})),
        ):
            configured = auth.configured_auth()

        self.assertEqual(configured.project_url, PROJECT)
        self.assertTrue(configured.account_deletion_enabled)

    def test_hard_deletes_only_the_verified_user_and_retries_the_same_id(self):
        user = {"id": USER_ID, "email": self.session.email}
        password_response = Mock(status_code=200, json=Mock(return_value={
            "user": user, "access_token": "verified-access", "refresh_token": "verified-refresh", "expires_in": 3600,
        }))
        with (
            patch.object(requests, "get", return_value=Mock(status_code=200, json=Mock(return_value=user))) as get,
            patch.object(requests, "post", side_effect=[password_response, Mock(status_code=204)]) as post,
            patch.object(requests, "delete", side_effect=[
                requests.ReadTimeout, Mock(status_code=404, headers={"x-sb-error-code": "user_not_found"}),
            ]) as delete,
            self.assertLogs("auth", level="WARNING"),
        ):
            self.assertEqual(self.client.delete_account(self.session, "current-password"), USER_ID)

        self.assertEqual(get.call_args.args, (f"{PROJECT}/auth/v1/user",))
        self.assertEqual(get.call_args.kwargs["headers"], {
            "apikey": "sb_publishable_test", "Authorization": "Bearer owner-access",
        })
        sign_in, sign_out = post.call_args_list
        self.assertEqual(sign_in.kwargs["json"], {"email": self.session.email, "password": "current-password"})
        self.assertEqual(sign_in.kwargs["headers"], {"apikey": "sb_publishable_test"})
        self.assertEqual(sign_out.kwargs["headers"]["Authorization"], "Bearer verified-access")
        self.assertEqual(sign_out.kwargs["params"], {"scope": "local"})
        expected_delete = call(
            f"{PROJECT}/auth/v1/admin/users/{USER_ID}",
            headers={"apikey": "sb_secret_test"}, params=None,
            json={"should_soft_delete": False}, timeout=(5, 15), allow_redirects=False,
        )
        self.assertEqual(delete.call_args_list, [expected_delete, expected_delete])

    def test_wrong_password_or_different_user_never_reaches_admin_delete(self):
        user = {"id": USER_ID, "email": self.session.email}
        other = auth.AuthSession(
            self.session.email, "other-access", "other-refresh", self.session.expires_at, user_id=OTHER_ID,
        )
        with (
            patch.object(requests, "get", return_value=Mock(status_code=200, json=Mock(return_value=user))),
            patch.object(self.client, "sign_in", side_effect=[auth.AuthError("Invalid password"), other]),
            patch.object(self.client, "sign_out") as sign_out,
            patch.object(requests, "delete") as delete,
        ):
            with self.assertRaisesRegex(auth.AuthError, "Invalid password"):
                self.client.delete_account(self.session, "wrong-password")
            with self.assertRaisesRegex(auth.AuthError, "Could not verify your account"):
                self.client.delete_account(self.session, "current-password")
            sign_out.assert_called_once_with(other)
            delete.assert_not_called()

    def test_profile_requires_confirmation_and_clears_only_the_deleted_accounts_sessions(self):
        other = auth.AuthSession(
            "other@example.com", "other-access", "other-refresh", self.session.expires_at, user_id=OTHER_ID,
        )
        sessions = {
            "other-tab": auth._BrowserSession(PROJECT, self.session, auth.monotonic()),
            "other-user": auth._BrowserSession(PROJECT, other, auth.monotonic()),
            "other-project": auth._BrowserSession("https://other.supabase.co", self.session, auth.monotonic()),
        }
        app = AppTest.from_string(APP)
        app.session_state[auth.SESSION_KEY] = self.session
        with (
            patch.object(auth, "configured_auth", return_value=self.client),
            patch.object(auth, "_browser_sessions", sessions),
            patch.object(self.client, "delete_account", side_effect=[auth.AuthError("Try again."), USER_ID]) as delete,
        ):
            app.run()
            app.button(key="solar_open_account_deletion").click().run()
            app.button(key="solar_cancel_account_deletion").click().run()
            self.assertFalse(any(button.label == "Permanently delete account" for button in app.button))
            delete.assert_not_called()

            app.button(key="solar_open_account_deletion").click().run()
            app.text_input(key="solar_delete_password").set_value("current-password")
            app.button(key="solar_submit_account_deletion").click().run()
            self.assertIn(
                "Enter your current password and confirm the permanent deletion.", [item.value for item in app.error],
            )
            delete.assert_not_called()

            self.confirm_deletion(app)
            self.assertEqual(app.title[0].value, "My Profile")
            self.assertIn("Try again.", [item.value for item in app.error])
            self.assertIn("other-tab", sessions)
            self.confirm_deletion(app)

        self.assertFalse(app.exception)
        self.assertEqual(delete.call_count, 2)
        delete.assert_called_with(self.session, "current-password")
        self.assertEqual(app.title[0].value, "Sign in")
        self.assertIn("Your SolarCast account and saved history were deleted.", [item.value for item in app.success])
        self.assertEqual(set(sessions), {"other-user", "other-project"})
        self.assertNotIn(auth.SESSION_KEY, app.session_state)

    @staticmethod
    def confirm_deletion(app):
        app.text_input(key="solar_delete_password").set_value("current-password")
        app.checkbox(key="solar_confirm_account_deletion").check()
        app.button(key="solar_submit_account_deletion").click().run()
