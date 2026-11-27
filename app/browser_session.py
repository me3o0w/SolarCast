"""Reconnect a browser tab to its server-side sign-in after a page refresh."""

import re

import streamlit as st


_COMPONENT_KEY = "solarcast_browser_session"
_session_bridge = st.components.v2.component(
    "solarcast_browser_session",
    html="<span hidden></span>",
    js="""
        export default function ({ data, setStateValue }) {
            const key = `solarcast.auth.v1:${window.location.pathname}`;
            let handle = "";
            try {
                if (data.handle === "") {
                    sessionStorage.removeItem(key);
                } else if (typeof data.handle === "string") {
                    sessionStorage.setItem(key, data.handle);
                } else {
                    handle = sessionStorage.getItem(key) ?? "";
                }
            } catch {
                // Sign-in still works for the current connection if storage is unavailable.
            }
            if (data.handle === null) setStateValue("handle", handle);
        }
    """,
)


def render_browser_session(handle):
    """Read with None, store a nonempty handle, or clear with an empty string."""
    result = _session_bridge(
        key=_COMPONENT_KEY, data={"handle": handle},
        default={"handle": None}, on_handle_change=lambda: None,
        height="content",
    )
    candidate = result.handle
    if isinstance(candidate, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", candidate):
        return candidate
    return None
