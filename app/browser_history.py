"""A private history key that survives new Streamlit sessions in the same browser."""

from hashlib import sha256
import re

import streamlit as st


_COMPONENT_KEY = "solarcast_history_browser"
_browser_token = st.components.v2.component(
    "solarcast_browser_token",
    html="<span hidden></span>",
    js="""
        export default function ({ data, setStateValue }) {
            if (data.ready) return;
            const key = "solarcast.prediction-history.v1";
            let token = "";
            try {
                token = localStorage.getItem(key) ?? "";
                if (!/^[0-9a-f]{64}$/.test(token)) {
                    const bytes = crypto.getRandomValues(new Uint8Array(32));
                    token = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
                    localStorage.setItem(key, token);
                }
            } catch {
                token = "";
            }
            setStateValue("token", token);
        }
    """,
)


def browser_history_key():
    state = st.session_state.get(_COMPONENT_KEY, {})
    result = _browser_token(
        key=_COMPONENT_KEY,
        data={"ready": state.get("token") is not None},
        default={"token": None}, on_token_change=lambda: None,
    )
    token = result.token
    if token is None:
        st.stop()
    if isinstance(token, str) and re.fullmatch(r"[0-9a-f]{64}", token):
        return sha256(token.encode("ascii")).hexdigest()
    return None
