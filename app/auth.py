"""Email and password authentication for SolarCast."""

from base64 import urlsafe_b64encode
from contextlib import suppress
from dataclasses import dataclass, field, replace
from hashlib import sha256
import hmac
import logging
import os
import re
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, time
import tomllib
from urllib.parse import urlsplit
from uuid import UUID

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

import loading as loading_ui
import styles
from browser_session import render_browser_session
from supabase_store import SECRETS_PATH, StoreError, server_key_headers


SESSION_KEY = "solar_auth_session"
BROWSER_HANDLE_KEY = "solar_auth_browser_handle"
BROWSER_SESSION_IDLE_SECONDS = 24 * 60 * 60
RECOVERY_SESSION_KEY = "solar_password_recovery_session"
RECOVERY_EMAIL_KEY = "solar_password_recovery_email"
RECOVERY_UNCONFIRMED_KEY = "solar_password_recovery_unconfirmed"
RECOVERY_QUERY = "solar_recovery"
SIGNUP_QUERY = "solar_signup"
SIGNUP_CONFIRMED_KEY = "solar_signup_confirmed"
SIGN_IN_RETURN_QUERY = "back_to_sign_in"
ACCOUNT_DELETION_OPEN_KEY = "solar_account_deletion_open"
INVALID_RECOVERY_LINK = "This reset link is invalid, expired, or already used. Request a new one."
INVALID_SIGNUP_LINK = "This confirmation link is invalid, expired, or already used. If you've already confirmed your email, sign in."
RECOVERY_LOADER = "Forgot password"
logger = logging.getLogger(__name__)


class AuthError(RuntimeError):
    """An authentication error safe to show in the app."""


class AuthReadTimeout(AuthError):
    """Supabase did not respond before the read deadline."""


class AuthSessionExpired(AuthError):
    """Supabase no longer accepts the session's refresh token."""


@dataclass(frozen=True, repr=False)
class AuthSession:
    email: str
    access_token: str
    refresh_token: str
    expires_at: int
    pending_email: str | None = None
    user_id: str | None = None


@dataclass(repr=False)
class _BrowserSession:
    project_url: str
    session: AuthSession
    last_used: float
    lock: Lock = field(default_factory=Lock)


_browser_sessions: dict[str, _BrowserSession] = {}
_browser_sessions_lock = Lock()


def _remember_sign_in(auth, session):
    handle = token_urlsafe(32)
    now = monotonic()
    with _browser_sessions_lock:
        expired = [key for key, entry in _browser_sessions.items()
                   if now - entry.last_used >= BROWSER_SESSION_IDLE_SECONDS]
        for key in expired:
            del _browser_sessions[key]
        _browser_sessions[handle] = _BrowserSession(auth.project_url, session, now)
    st.session_state[BROWSER_HANDLE_KEY] = handle
    st.session_state[SESSION_KEY] = session
    return handle


def _get_browser_session(handle, *, project_url=None, touch=False):
    with _browser_sessions_lock:
        entry = _browser_sessions.get(handle)
        if entry is None or (project_url is not None and entry.project_url != project_url):
            return None
        now = monotonic()
        if now - entry.last_used >= BROWSER_SESSION_IDLE_SECONDS:
            del _browser_sessions[handle]
            return None
        if touch:
            entry.last_used = now
        return entry


def _forget_browser_session(auth, handle):
    with _browser_sessions_lock:
        entry = _browser_sessions.get(handle)
        if entry is not None and entry.project_url == auth.project_url:
            return _browser_sessions.pop(handle)
    return None


def _forget_account_sessions(auth, user_id):
    with _browser_sessions_lock:
        handles = [handle for handle, entry in _browser_sessions.items()
                   if entry.project_url == auth.project_url and entry.session.user_id == user_id]
        for handle in handles:
            del _browser_sessions[handle]


def _clear_sign_in(auth, handle):
    entry = _forget_browser_session(auth, handle)
    st.session_state.clear()
    st.session_state[BROWSER_HANDLE_KEY] = ""
    return entry


def _restore_sign_in(auth, handle):
    entry = _get_browser_session(handle, project_url=auth.project_url, touch=True)
    if entry is None:
        raise AuthSessionExpired
    with entry.lock:
        if _get_browser_session(handle, project_url=auth.project_url) is None:
            raise AuthSessionExpired
        if entry.session.expires_at <= time():
            entry.session = auth.refresh(entry.session)
            if _get_browser_session(handle, project_url=auth.project_url) is None:
                raise AuthSessionExpired
        return entry.session


def _update_sign_in(auth, session, *, email_only=False):
    handle = st.session_state.get(BROWSER_HANDLE_KEY)
    entry = _get_browser_session(handle, project_url=auth.project_url)
    if entry is None:
        st.rerun()
    with entry.lock:
        if email_only:
            session = replace(entry.session, email=session.email, pending_email=session.pending_email)
        entry.session = session
    st.session_state[SESSION_KEY] = session
    return session


def _auth_response_data(response):
    try:
        data = response.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise AuthError("The authentication service returned an unexpected response. Please try again.")
    return data


def _account_emails(user):
    email = user.get("email") if isinstance(user, dict) else None
    pending = user.get("new_email") if isinstance(user, dict) else None
    if not isinstance(email, str) or not email or (pending is not None and not isinstance(pending, str)):
        raise AuthError("The authentication service returned invalid account details. Please try again.")
    return email, pending or None


def _session_from_data(data):
    try:
        email, pending_email = _account_emails(data["user"])
        access_token = data["access_token"]
        refresh_token = data["refresh_token"]
        expires_at = data.get("expires_at")
        if expires_at is None:
            expires_in = data["expires_in"]
            if type(expires_in) is not int or expires_in <= 0:
                raise ValueError
            expires_at = int(time()) + expires_in
        if not all(isinstance(value, str) and value for value in (access_token, refresh_token)):
            raise ValueError
        if type(expires_at) is not int or expires_at <= time():
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise AuthError("The authentication service returned an invalid session. Please try again.") from None
    return AuthSession(email, access_token, refresh_token, expires_at, pending_email, data["user"].get("id"))


def _pkce_verifier(state, purpose):
    # Derive the PKCE verifier on the server so links work in a new browser session.
    key = st.get_option("server.cookieSecret").encode("utf-8")
    digest = hmac.digest(key, f"solarcast-{purpose}:{state}".encode("ascii"), "sha256")
    return urlsafe_b64encode(digest).decode("ascii").rstrip("=")


class SupabaseAuth:
    def __init__(self, url, key, *, redirect_url, recovery_codes_enabled=False, server_key=None):
        self.project_url = url
        self.endpoint = f"{url.rstrip('/')}/auth/v1"
        self.key = key
        self.redirect_url = redirect_url
        self.recovery_codes_enabled = recovery_codes_enabled
        self._admin_headers = None
        if isinstance(server_key, str) and server_key.strip():
            with suppress(StoreError):
                self._admin_headers = server_key_headers(server_key.strip())

    @property
    def account_deletion_enabled(self):
        return self._admin_headers is not None

    def _request(self, send, path, *, params=None, payload=None, access_token=None, timeout=(5, 15), admin=False):
        headers = {"apikey": self.key}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        if admin:
            headers = self._admin_headers
        operation = "admin/users" if admin else path
        try:
            return send(
                f"{self.endpoint}/{path}", headers=headers, params=params, json=payload,
                timeout=timeout, allow_redirects=False,
            )
        except requests.ReadTimeout:
            logger.warning("Supabase Auth %s timed out waiting for a response", operation)
            raise AuthReadTimeout("The authentication service took too long to respond. Please try again.") from None
        except requests.RequestException as error:
            logger.warning("Supabase Auth %s request failed (%s)", operation, type(error).__name__)
            raise AuthError("Could not reach the authentication service. Please try again.") from None

    def _session(self, grant_type, payload):
        response = self._request(requests.post, "token", params={"grant_type": grant_type}, payload=payload)
        if response.status_code == 429:
            raise AuthError("Too many sign-in attempts. Wait a moment and try again.")
        if response.status_code in (400, 422) and grant_type == "password":
            raise AuthError("Sign-in failed. Check your email and password and confirm your email address.")
        if response.status_code in (400, 401, 403, 422) and grant_type == "refresh_token":
            raise AuthSessionExpired
        if response.status_code != 200:
            raise AuthError("The sign-in service could not complete the request. Please try again.")
        return _session_from_data(_auth_response_data(response))

    def sign_in(self, email, password):
        return self._session("password", {"email": email, "password": password})

    def _pkce_callback(self, query_name, purpose):
        state = token_urlsafe(32)
        verifier = _pkce_verifier(state, purpose)
        challenge = urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
        redirect = urlsplit(self.redirect_url)
        callback = redirect._replace(path=redirect.path or "/", query=f"{query_name}={state}").geturl()
        return callback, {"code_challenge": challenge, "code_challenge_method": "s256"}

    def request_password_reset(self, email):
        callback, pkce = self._pkce_callback(RECOVERY_QUERY, "password-recovery")
        try:
            response = self._request(
                requests.post, "recover", params={"redirect_to": callback}, timeout=(5, 30),
                payload={"email": email, **pkce},
            )
        except AuthReadTimeout:
            # Supabase may have already sent the email.
            return False
        if response.status_code != 200:
            # Some rejections only occur for registered addresses. Log them without
            # exposing the address or changing the public response for those users.
            code = response.headers.get("x-sb-error-code") or "unknown"
            if not re.fullmatch(r"[a-z_]{1,64}", code):
                code = "unknown"
            logger.warning("Supabase password recovery returned HTTP %d (%s)", response.status_code, code)
            if code == "over_request_rate_limit":
                raise AuthError("Too many requests. Wait a moment and try again.")
        return True

    def _exchange_pkce_code(self, state, code, *, purpose, invalid_link):
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", state) or not code or len(code) > 256:
            raise AuthError(invalid_link)
        response = self._request(
            requests.post, "token", params={"grant_type": "pkce"},
            payload={"auth_code": code, "code_verifier": _pkce_verifier(state, purpose)},
        )
        if response.status_code != 200:
            raise AuthError(invalid_link)
        return _session_from_data(_auth_response_data(response))

    def exchange_recovery_code(self, state, code):
        return self._exchange_pkce_code(state, code, purpose="password-recovery", invalid_link=INVALID_RECOVERY_LINK)

    def confirm_signup(self, state, code):
        return self._exchange_pkce_code(state, code, purpose="email-signup", invalid_link=INVALID_SIGNUP_LINK)

    def verify_recovery_otp(self, email, code):
        response = self._request(
            requests.post, "verify", payload={"email": email, "token": code, "type": "recovery"},
        )
        if response.status_code == 429:
            raise AuthError("Too many attempts. Wait a moment and try again.")
        if response.status_code != 200:
            raise AuthError("This code is invalid, expired, or already used. Try again or request a new code.")
        return _session_from_data(_auth_response_data(response))

    def sign_up(self, email, password):
        """Return a session if Supabase signs in the new user immediately."""
        callback, pkce = self._pkce_callback(SIGNUP_QUERY, "email-signup")
        response = self._request(
            requests.post, "signup", params={"redirect_to": callback},
            payload={"email": email, "password": password, **pkce},
        )
        if response.status_code == 429:
            raise AuthError("Too many sign-up attempts. Wait a moment and try again.")
        if response.status_code >= 500:
            logger.warning("Supabase Auth signup returned HTTP %d", response.status_code)
            data = {}
            with suppress(AuthError):
                data = _auth_response_data(response)
            if data.get("msg") == "Error sending confirmation email":
                raise AuthError("SolarCast couldn't send the confirmation email. Please try signing up later.")
            raise AuthError("Sign-up is temporarily unavailable. Please try again later.")

        data = _auth_response_data(response)
        if not 200 <= response.status_code < 300:
            code = data.get("error_code") or data.get("code")
            if code in ("user_already_exists", "email_exists"):
                return None
            messages = {
                "signup_disabled": "Sign-ups are currently disabled for SolarCast.",
                "email_address_invalid": "Enter a valid email address.",
                "weak_password": "Choose a longer or stronger password.",
                "email_address_not_authorized": "SolarCast can't send confirmation emails to this address.",
            }
            message = messages.get(code) if isinstance(code, str) else None
            raise AuthError(message or "Could not create an account. Check your details and try again.")

        if data.get("access_token") is not None or data.get("refresh_token") is not None:
            return _session_from_data(data)
        user = data.get("user", data)
        if isinstance(user, dict) and isinstance(user.get("id"), str) and user["id"]:
            return None
        raise AuthError("The authentication service returned an unexpected response. Please try again.")

    def refresh(self, session):
        return self._session("refresh_token", {"refresh_token": session.refresh_token})

    def change_email(self, session, new_email):
        response = self._request(
            requests.put, "user", params={"redirect_to": self.redirect_url},
            access_token=session.access_token, payload={"email": new_email},
        )
        if response.status_code == 429:
            raise AuthError("Too many requests. Wait a moment and try again.")
        data = _auth_response_data(response)
        if response.status_code != 200:
            code = data.get("error_code") or data.get("code")
            messages = {
                "email_address_invalid": "Enter a valid email address.",
                "email_address_not_authorized": "SolarCast can't send a confirmation email to this address.",
                "email_exists": "This email address is already in use.",
                "user_already_exists": "This email address is already in use.",
            }
            message = messages.get(code) if isinstance(code, str) else None
            raise AuthError(message or "Could not request an email change. Please try again.")
        email, pending_email = _account_emails(data)
        return replace(session, email=email, pending_email=pending_email)

    def email_status(self, session):
        response = self._request(requests.get, "user", access_token=session.access_token)
        if response.status_code != 200:
            raise AuthError("Could not check your email status. Please try again.")
        email, pending_email = _account_emails(_auth_response_data(response))
        return replace(session, email=email, pending_email=pending_email)

    def change_password(self, session, current_password, new_password):
        # Supabase's current-password check is configurable. A fresh sign-in
        # verifies the password and satisfies recent sign-in requirements.
        if session.pending_email:
            session = self.email_status(session)
        verified = self.sign_in(session.email, current_password)
        try:
            self._update_password(verified, new_password, current_password=current_password)
        except AuthError:
            with suppress(AuthError):
                self.sign_out(verified)
            raise
        # Supabase keeps the session that made the update and revokes the others.
        return verified

    def delete_account(self, session, password):
        if not self.account_deletion_enabled:
            raise AuthError("Account deletion is temporarily unavailable.")
        response = self._request(requests.get, "user", access_token=session.access_token)
        if response.status_code in (401, 403):
            raise AuthSessionExpired
        if response.status_code != 200:
            raise AuthError("Could not verify your account. Please try again.")
        user = _auth_response_data(response)
        email, _ = _account_emails(user)
        try:
            user_id = str(UUID(user["id"]))
        except (AttributeError, KeyError, TypeError, ValueError):
            raise AuthError("Could not verify your account. Please try again.") from None

        verified = self.sign_in(email, password)
        with suppress(AuthError):
            self.sign_out(verified)
        if verified.user_id != user_id:
            raise AuthError("Could not verify your account. Please sign in again before retrying.")

        path = f"admin/users/{user_id}"
        payload = {"should_soft_delete": False}
        try:
            response = self._request(requests.delete, path, payload=payload, admin=True)
        except AuthReadTimeout:
            # Retry the same verified ID in case the first request already committed.
            response = self._request(requests.delete, path, payload=payload, admin=True)
        if response.status_code in (200, 204) or (
            response.status_code == 404 and response.headers.get("x-sb-error-code") == "user_not_found"
        ):
            return user_id
        logger.warning("Supabase account deletion returned HTTP %d", response.status_code)
        raise AuthError("Could not delete your account. Please try again.")

    def reset_password(self, recovery, new_password):
        self._update_password(recovery, new_password)
        with suppress(AuthError):
            self.sign_out(recovery)

    def _update_password(self, session, new_password, *, current_password=None):
        payload = {"password": new_password}
        if current_password is not None:
            payload["current_password"] = current_password
        response = self._request(requests.put, "user", access_token=session.access_token, payload=payload)
        if response.status_code == 200:
            return
        if response.status_code == 429:
            raise AuthError("Too many requests. Wait a moment and try again.")
        if current_password is None and response.status_code in (401, 403):
            raise AuthError("Your password reset session is no longer valid. Request a new reset email.")
        data = _auth_response_data(response)
        code = data.get("error_code") or data.get("code")
        messages = {
            "current_password_mismatch": "The current password is incorrect.",
            "same_password": "Choose a password different from your current password.",
            "weak_password": "Choose a longer or stronger password.",
        }
        message = messages.get(code) if isinstance(code, str) else None
        raise AuthError(message or "Could not change your password. Please try again.")

    def sign_out(self, session):
        response = self._request(
            requests.post, "logout", params={"scope": "local"}, access_token=session.access_token,
        )
        if response.status_code not in (204, 401, 403, 404):
            raise AuthError("Could not end the Supabase session.")


def configured_auth():
    try:
        try:
            settings = st.secrets.get("supabase", {})
        except StreamlitSecretNotFoundError:
            settings = {}
        if not settings and SECRETS_PATH.exists():
            with SECRETS_PATH.open("rb") as file:
                settings = tomllib.load(file).get("supabase", {})
        url = os.environ.get("SUPABASE_URL", settings.get("url", "")).strip()
        key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", settings.get("publishable_key", "")).strip()
        server_key = os.environ.get("SUPABASE_SECRET_KEY", "").strip() or settings.get("secret_key")
        redirect_url = os.environ.get(
            "SUPABASE_AUTH_REDIRECT_URL",
            settings.get("auth_redirect_url", f"http://localhost:{st.get_option('server.port')}"),
        ).strip()
        parsed = urlsplit(url)
        redirect = urlsplit(redirect_url)
    except (AttributeError, OSError, ValueError):
        raise AuthError("Unable to read the Supabase sign-in settings.") from None
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
            parsed.password or parsed.query or parsed.fragment or parsed.path not in ("", "/")
            or not key.startswith("sb_publishable_")):
        raise AuthError("To enable sign-in, configure the Supabase project URL and publishable key.")
    local_http = redirect.scheme == "http" and redirect.hostname in ("localhost", "127.0.0.1", "::1")
    if ((redirect.scheme != "https" and not local_http) or not redirect.hostname
            or redirect.username is not None or redirect.password is not None
            or redirect.query or redirect.fragment):
        raise AuthError("Set the confirmation redirect to SolarCast's HTTPS URL or a local HTTP URL.")
    return SupabaseAuth(
        url, key, redirect_url=redirect_url,
        recovery_codes_enabled=settings.get("password_recovery_codes_enabled") is True,
        server_key=server_key,
    )


def auth_session_needs_refresh():
    session = st.session_state.get(SESSION_KEY)
    if session is None:
        return False
    handle = st.session_state.get(BROWSER_HANDLE_KEY)
    return session.expires_at <= time() or _get_browser_session(handle) is None


def _render_reset_request(auth):
    st.subheader("Forgot password?")
    email = st.session_state.get(RECOVERY_EMAIL_KEY)
    if email is not None:
        _render_recovery_inbox(auth, email)
        return
    with st.form("solar_request_password_reset", clear_on_submit=True, border=False):
        address = st.text_input("Account email", autocomplete="email").strip()
        submitted = st.form_submit_button("Send reset link", type="primary", width="stretch")
    if not submitted:
        return
    if not re.fullmatch(r"[^@\s]+@[^@\s]+", address):
        st.error("Enter a valid email address.")
        return
    try:
        _send_recovery_email(auth, address)
    except AuthError as error:
        st.error(str(error))
        return
    st.session_state[RECOVERY_EMAIL_KEY] = address
    st.rerun()


def _send_recovery_email(auth, email):
    with loading_ui.PageLoading(RECOVERY_LOADER, message="Requesting a reset email"):
        responded = auth.request_password_reset(email)
    st.session_state[RECOVERY_UNCONFIRMED_KEY] = not responded


def _render_recovery_inbox(auth, email):
    st.text(email)
    st.info("If an account exists for this address, check your inbox and spam folder for the reset email.")
    submitted = False
    if auth.recovery_codes_enabled:
        st.caption("Open the reset link or enter the one-time code from the email.")
        with st.form("solar_verify_password_reset", clear_on_submit=True, border=False):
            code = st.text_input("Reset code", autocomplete="one-time-code", max_chars=10).strip()
            submitted = st.form_submit_button("Verify code", type="primary", width="stretch")
    with st.container(horizontal=True, gap="small"):
        resend = st.button("Resend reset email", key="solar_resend_reset_code")
        if st.button("Use a different email", key="solar_change_reset_email"):
            st.session_state.pop(RECOVERY_EMAIL_KEY, None)
            st.session_state.pop(RECOVERY_UNCONFIRMED_KEY, None)
            st.rerun()
    try:
        if resend:
            _send_recovery_email(auth, email)
            if not st.session_state[RECOVERY_UNCONFIRMED_KEY]:
                st.caption("Check your inbox for the latest reset email.")
        elif submitted:
            if not re.fullmatch(r"[0-9]{6,10}", code):
                raise AuthError("Enter the numbers from your reset email.")
            with loading_ui.PageLoading(RECOVERY_LOADER, message="Verifying your code"):
                st.session_state[RECOVERY_SESSION_KEY] = auth.verify_recovery_otp(email, code)
            st.session_state.pop(RECOVERY_EMAIL_KEY, None)
            st.session_state.pop(RECOVERY_UNCONFIRMED_KEY, None)
            st.query_params.pop("forgot_password", None)
            st.rerun()
    except AuthError as error:
        st.error(str(error))
    if st.session_state.get(RECOVERY_UNCONFIRMED_KEY):
        st.warning("The email service took too long to respond. Check your inbox before requesting another reset email.")


def _render_auth_form(auth):
    heading = st.empty()
    action = st.segmented_control(
        "Account access", ("Sign in", "Sign up"), default="Sign in", required=True,
        key="solar_auth_action", label_visibility="collapsed", width="stretch",
    )
    signing_up = action == "Sign up"
    heading.title("Create account" if signing_up else "Sign in", anchor=False)
    form_key = "solar_sign_up" if signing_up else "solar_sign_in"
    with st.form(form_key, clear_on_submit=True):
        email = st.text_input(
            "Email", autocomplete="email" if signing_up else "username",
            placeholder="Email address", label_visibility="collapsed", icon=":material/person:",
        ).strip()
        password = st.text_input(
            "Password", type="password", autocomplete="new-password" if signing_up else "current-password",
            placeholder="Password", label_visibility="collapsed", icon=":material/lock:",
        )
        confirmation = password
        if signing_up:
            confirmation = st.text_input(
                "Confirm password", type="password", autocomplete="new-password",
                placeholder="Confirm password", label_visibility="collapsed", icon=":material/lock:",
            )
        else:
            st.html(
                '<div class="sc-auth-forgot"><a class="sc-auth-link" href="?forgot_password=1">'
                'Forgot password?</a></div>'
            )
        submitted = st.form_submit_button(action, type="primary", width="stretch")
    if not submitted:
        return
    if not email or not password:
        st.error("Enter your email and password.")
        return
    if confirmation != password:
        st.error("Passwords must match.")
        return

    try:
        message = "Creating your account…" if signing_up else "Signing in…"
        with st.spinner(message):
            session = auth.sign_up(email, password) if signing_up else auth.sign_in(email, password)
    except AuthError as error:
        st.error(str(error))
        return
    if session is None:
        st.info(
            "If your email needs confirmation, check your inbox for the confirmation link. "
            "Confirm your email to open the SolarCast welcome page."
        )
        return
    _forget_browser_session(auth, st.session_state.get(BROWSER_HANDLE_KEY))
    _remember_sign_in(auth, session)
    st.rerun()


def _take_auth_callback(query_name):
    query = st.query_params
    if query_name not in query:
        return None
    state, code = query[query_name], query.get("code", "")
    for key in (query_name, "code", "error", "error_code", "error_description"):
        query.pop(key, None)
    return state, code


def _accept_recovery_link(auth):
    callback = _take_auth_callback(RECOVERY_QUERY)
    if callback is None:
        return None
    st.session_state.pop(RECOVERY_SESSION_KEY, None)
    try:
        st.session_state[RECOVERY_SESSION_KEY] = auth.exchange_recovery_code(*callback)
    except AuthError as error:
        return str(error)
    st.session_state.pop(RECOVERY_EMAIL_KEY, None)
    st.session_state.pop(RECOVERY_UNCONFIRMED_KEY, None)
    st.query_params.pop("forgot_password", None)
    return None


def _render_password_reset(auth, recovery, handle):
    st.subheader("Reset password")
    st.text(recovery.email)
    with st.form("solar_reset_password", clear_on_submit=True):
        new = st.text_input("New password", type="password", autocomplete="new-password")
        confirm = st.text_input("Confirm new password", type="password", autocomplete="new-password")
        submitted = st.form_submit_button("Reset password", type="primary", width="stretch")
    if not submitted:
        return
    if not new or new != confirm:
        st.error("Enter a new password and confirm it.")
        return
    try:
        with loading_ui.PageLoading(RECOVERY_LOADER, message="Resetting your password"):
            auth.reset_password(recovery, new)
    except AuthError as error:
        st.error(str(error))
        return

    st.session_state.pop(RECOVERY_SESSION_KEY, None)
    entry = _get_browser_session(handle, project_url=auth.project_url)
    if entry is not None and entry.session.email.casefold() == recovery.email.casefold():
        _clear_sign_in(auth, handle)
    st.session_state.solar_password_reset_complete = True
    st.rerun()


def require_sign_in():
    try:
        auth = configured_auth()
    except AuthError as error:
        st.error(str(error))
        st.stop()

    signup_notice = None
    signup_callback = _take_auth_callback(SIGNUP_QUERY)
    if signup_callback is not None:
        try:
            session = auth.confirm_signup(*signup_callback)
        except AuthError as error:
            signup_notice = str(error)
        else:
            _forget_browser_session(auth, st.session_state.get(BROWSER_HANDLE_KEY))
            st.session_state[SIGNUP_CONFIRMED_KEY] = _remember_sign_in(auth, session)

    recovery_notice = _accept_recovery_link(auth)
    recovery = st.session_state.get(RECOVERY_SESSION_KEY)
    if recovery is not None and recovery.expires_at <= time():
        st.session_state.pop(RECOVERY_SESSION_KEY, None)
        recovery = None
        recovery_notice = "Your password reset session expired. Request a new reset email."
    requesting_reset = st.query_params.get("forgot_password") == "1"
    handle = st.session_state.get(BROWSER_HANDLE_KEY)
    if handle is None and (existing := st.session_state.get(SESSION_KEY)) is not None:
        handle = _remember_sign_in(auth, existing)
    browser_handle = render_browser_session(handle)
    if handle is None:
        handle = browser_handle

    session_error = None
    if handle and recovery is None and not requesting_reset and not (signup_notice or recovery_notice):
        st.session_state[BROWSER_HANDLE_KEY] = handle
        try:
            session = _restore_sign_in(auth, handle)
        except AuthSessionExpired:
            _clear_sign_in(auth, handle)
            st.session_state.solar_auth_session_ended = True
            st.rerun()
        except AuthError as error:
            session_error = str(error)
        else:
            st.session_state[SESSION_KEY] = session
            if st.session_state.get(SIGNUP_CONFIRMED_KEY) == handle:
                if styles.render_signup_welcome():
                    st.session_state.pop(SIGNUP_CONFIRMED_KEY, None)
                    st.rerun()
                st.stop()
            return auth, session

    styles.apply_auth_styles()
    with st.container(key="solar_auth_panel", width=420):
        returning_to_sign_in = st.query_params.pop(SIGN_IN_RETURN_QUERY, None) == "1"
        in_recovery = recovery is not None or requesting_reset
        if in_recovery:
            st.title("SolarCast", anchor=False)
        if st.session_state.pop("solar_auth_session_ended", False):
            st.warning("Your session ended. Please sign in again.")
        if session_error:
            st.error(session_error)
            st.button("Retry session", key="solar_retry_session")
        notice = st.session_state.pop("solar_sign_out_notice", None)
        if notice:
            st.warning(notice)
        if recovery_notice:
            st.warning(recovery_notice)
        if signup_notice:
            st.warning(signup_notice)
        if st.session_state.pop("solar_password_reset_complete", False):
            st.success("Password reset. Sign in with your new password.")
        if st.session_state.pop("solar_account_deleted", False):
            st.success("Your SolarCast account and saved history were deleted.")
        if recovery is not None:
            _render_password_reset(auth, recovery, handle)
        elif requesting_reset:
            opening = not st.session_state.get("solar_recovery_page_opened", False)
            st.session_state.solar_recovery_page_opened = True
            with loading_ui.PageLoading(RECOVERY_LOADER, enabled=opening):
                _render_reset_request(auth)
        else:
            with loading_ui.PageLoading("Sign in", enabled=returning_to_sign_in):
                _render_auth_form(auth)
        if in_recovery:
            st.html(f'<a class="sc-auth-link" href="?{SIGN_IN_RETURN_QUERY}=1">Back to sign in</a>')
    st.stop()


def render_sign_out(auth, session, *, button_key="solar_sign_out"):
    if st.button("Sign out", key=button_key, icon=":material/logout:", width="stretch"):
        entry = _clear_sign_in(auth, st.session_state.get(BROWSER_HANDLE_KEY))
        if entry is not None:
            with entry.lock:
                session = entry.session
        try:
            auth.sign_out(session)
        except AuthError:
            st.session_state.solar_sign_out_notice = (
                "Signed out of SolarCast. Supabase could not confirm session revocation."
            )
        st.rerun()


def _render_email_settings(auth, session):
    st.caption("Email address")
    with st.container(
        key="solar_profile_email_row", horizontal=True, wrap=False,
        vertical_alignment="center", horizontal_alignment="distribute",
    ):
        address = st.empty()
        with st.popover("Change email"):
            with st.form("solar_change_email", clear_on_submit=True, border=False):
                new_email = st.text_input("New email address", autocomplete="email").strip()
                submitted = st.form_submit_button("Send confirmation", type="primary", width="stretch")

    previous = session
    if submitted:
        try:
            if not new_email or new_email.casefold() == session.email.casefold():
                raise AuthError("Enter a different email address.")
            with st.spinner("Requesting an email change…"):
                session = auth.change_email(session, new_email)
        except AuthError as error:
            st.error(str(error))
    if session.pending_email and st.button("Check confirmation status", key="solar_check_email"):
        try:
            with st.spinner("Checking email confirmation…"):
                session = auth.email_status(session)
            if not session.pending_email and session.email == previous.email:
                st.info("There is no pending email change. Enter the new address to request another confirmation.")
        except AuthError as error:
            st.error(str(error))

    if session != previous:
        session = _update_sign_in(auth, session, email_only=True)
    address.text(session.email)
    if session.email != previous.email:
        st.success("Account email updated.")
    if session.pending_email:
        st.caption("Pending email address")
        st.text(session.pending_email)
        st.info("Follow the confirmation links from Supabase. Check both your current and new inboxes.")
    return session


def render_profile(auth, session):
    st.title("My Profile")
    with st.container(border=True, width=440):
        st.subheader("Account")
        session = _render_email_settings(auth, session)
        render_sign_out(auth, session, button_key="solar_profile_sign_out")

    _render_password_settings(auth, session)

    with st.container(border=True, width=440):
        enabled = auth.account_deletion_enabled
        if st.button(
            "Delete account", key="solar_open_account_deletion", icon=":material/delete_forever:",
            width="stretch", disabled=not enabled,
        ):
            st.session_state[ACCOUNT_DELETION_OPEN_KEY] = True
        if enabled and st.session_state.get(ACCOUNT_DELETION_OPEN_KEY):
            _render_account_deletion(auth, session)
        if not enabled:
            st.caption("Account deletion is temporarily unavailable.")


def _render_password_settings(auth, session):
    with st.container(border=True, width=440):
        st.subheader("Change password")
        with st.form("solar_change_password", clear_on_submit=True, border=False):
            current = st.text_input("Current password", type="password", autocomplete="current-password")
            new = st.text_input("New password", type="password", autocomplete="new-password")
            confirm = st.text_input("Confirm new password", type="password", autocomplete="new-password")
            submitted = st.form_submit_button("Update password", type="primary", width="stretch")
        if not submitted:
            return
        if not current or not new or not confirm:
            st.error("Complete all three password fields.")
        elif new != confirm:
            st.error("The new passwords do not match.")
        elif new == current:
            st.error("Choose a password different from your current password.")
        else:
            try:
                with st.spinner("Updating your password…"):
                    _update_sign_in(auth, auth.change_password(session, current, new))
            except AuthError as error:
                st.error(str(error))
            else:
                st.success("Password updated. Use your new password the next time you sign in.")


def _close_account_deletion():
    st.session_state.pop(ACCOUNT_DELETION_OPEN_KEY, None)


@st.dialog("Delete account", on_dismiss=_close_account_deletion)
def _render_account_deletion(auth, session):
    st.text(session.email)
    st.warning("This permanently deletes your SolarCast account and its saved prediction and forecast history.")
    with st.form("solar_delete_account", clear_on_submit=True, enter_to_submit=False, border=False):
        password = st.text_input(
            "Current password", key="solar_delete_password", type="password", autocomplete="current-password",
        )
        confirmed = st.checkbox("I understand that this action is permanent.", key="solar_confirm_account_deletion")
        submitted = st.form_submit_button("Permanently delete account", key="solar_submit_account_deletion", type="primary")
    if st.button("Cancel", key="solar_cancel_account_deletion"):
        _close_account_deletion()
        st.rerun()
    if not submitted:
        return
    if not password or not confirmed:
        st.error("Enter your current password and confirm the permanent deletion.")
        return

    handle = st.session_state.get(BROWSER_HANDLE_KEY)
    try:
        with st.spinner("Deleting your account…"):
            user_id = auth.delete_account(session, password)
    except AuthSessionExpired:
        _clear_sign_in(auth, handle)
        st.session_state.solar_auth_session_ended = True
        st.rerun()
    except AuthError as error:
        st.error(str(error))
        return

    _forget_account_sessions(auth, user_id)
    _clear_sign_in(auth, handle)
    st.session_state.solar_account_deleted = True
    st.rerun()
    