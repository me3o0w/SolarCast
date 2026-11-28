from base64 import b64encode
from datetime import datetime, timedelta, timezone
from pathlib import Path
from html import escape
from importlib import reload
from logging import getLogger
from math import isfinite
from uuid import uuid4

import pandas as pd
import requests
import streamlit as st

from auth import auth_session_needs_refresh, render_profile, render_sign_out, require_sign_in
from appearance import render_appearance_switch
from config import LOCAL_TIME, REFRESH_INTERVAL
from live_location import render_live_location
from weather_client import get_current_conditions
from history import render_history
from forecast import render_forecast
from weather import render_weather
from prediction_history import overview_hour, render_prediction_history, save_prediction
import loading as loading_ui
import styles as theme_ui
from manual_pred import render_manual_prediction
from terms import render_terms
from about import render_about
from model_loader import model
from supabase_store import ACCOUNT_PREDICTION_TABLE, SupabaseStore

# OneDrive can miss module-change notifications. Reload these stateless UI
# modules on each Streamlit rerun so the scene, timing, and CSS stay in sync.
SolarLoading = reload(loading_ui).SolarLoading
PageLoading = loading_ui.PageLoading
apply_styles = reload(theme_ui).apply_styles

LOGGER = getLogger(__name__)
LOGO_PATH = Path(__file__).with_name("logo.png")
LOGO_DATA = b64encode(LOGO_PATH.read_bytes()).decode("ascii")
NAVIGATION_GROUPS = (
    ("solar_sidebar_outlook", (
        ("Overview", ":material/dashboard:"),
        ("Next-day forecast", ":material/wb_sunny:"),
        ("Weather", ":material/cloud:"),
    )),
    ("solar_sidebar_predictions", (
        ("Prediction history", ":material/history:"),
        ("Manual prediction", ":material/tune:"),
        ("Power history", ":material/show_chart:"),
    )),
    ("solar_sidebar_information", (
        ("My Profile", ":material/account_circle:"),
        ("Terms and Conditions", ":material/gavel:"),
        ("About", ":material/info:"),
    )),
)

st.set_page_config(
    page_title="SolarCast",
    page_icon=str(LOGO_PATH),
    layout="wide",
    initial_sidebar_state="auto",
)
@st.cache_resource(show_spinner=False)
def probe_default_weather():
    try:
        get_current_conditions()
        LOGGER.warning("Cloud weather probe succeeded for the default location.")
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        response = getattr(error, "response", None)
        reason = getattr(error.args[0], "reason", None) if error.args else None
        LOGGER.warning(
            "Cloud weather probe failed (%s, HTTP status %s, network reason %s).",
            type(error).__name__, response.status_code if response is not None else "unavailable",
            type(reason).__name__ if reason is not None else "unavailable",
        )


probe_default_weather()
apply_styles()
auth, auth_session = require_sign_in()
prediction_store = SupabaseStore(
    auth.project_url, auth.key, access_token=auth_session.access_token,
    account_table=ACCOUNT_PREDICTION_TABLE,
)


@st.cache_data(ttl=REFRESH_INTERVAL, show_spinner=False)
def fetch_weather(latitude, longitude):
    ambient, irradiation = get_current_conditions(latitude, longitude)
    return ambient, irradiation, datetime.now(timezone.utc)


def render_power_panel(now, output, status):
    status_symbols = {
        "Low generation": '<path d="M12 3 2 21h20L12 3Z"/><path d="M12 9v5"/><circle cx="12" cy="17" r=".7" fill="currentColor" stroke="none"/>',
        "Moderate generation": '<circle cx="12" cy="12" r="9"/><path d="M7 12h10"/>',
        "High generation": '<circle cx="12" cy="12" r="9"/><path d="M12 17V7m-4 4 4-4 4 4"/>',
    }
    symbol = status_symbols.get(status, '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')
    st.markdown(
        '<section class="sc-hero" aria-label="Solar generation outlook">'
        '<div><h1 class="sc-title">Solar generation outlook</h1>'
        f'<time datetime="{now.isoformat()}">{now:%d %b %Y · %I:%M %p} PHT</time></div>'
        '<div><div class="sc-power-label">Predicted AC power</div>'
        f'<div class="sc-number">{escape(output)}</div>'
        '<div class="sc-status" role="status" aria-live="polite" aria-atomic="true">'
        '<svg class="sc-status-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        f'{symbol}</svg><span>{escape(status)}</span></div></div></section>',
        unsafe_allow_html=True,
    )


def refresh_outlook(coordinates):
    st.session_state.solar_refresh_requested = True
    fetch_weather.clear(*coordinates)


@st.fragment(run_every=REFRESH_INTERVAL)
def render_overview(location):
    if auth_session_needs_refresh():
        st.rerun()
    coordinates = location.coordinates
    with st.container(key="overview_actions", horizontal=True, horizontal_alignment="right"):
        st.button("Refresh outlook", icon=":material/refresh:", key="refresh_weather",
                  on_click=refresh_outlook, args=(coordinates,))
    now = datetime.now(LOCAL_TIME)
    conditions = None
    using_recent_weather = False
    show_refresh = st.session_state.pop("solar_refresh_requested", False)
    show_intro = not st.session_state.get("solar_intro_shown", False)
    st.session_state.solar_intro_shown = True
    with (
        PageLoading("Overview", enabled=show_refresh, message="Refreshing your solar generation outlook"),
        SolarLoading(minimum_duration=12.0, enabled=show_intro and not show_refresh) as loading,
    ):
        try:
            conditions = fetch_weather(*coordinates)
            st.session_state.solar_last_weather = (*conditions, *coordinates)
        except (requests.RequestException, ValueError, KeyError, TypeError) as error:
            response = getattr(error, "response", None)
            LOGGER.warning(
                "Current weather request failed (%s, HTTP status %s).",
                type(error).__name__, response.status_code if response is not None else "unavailable",
            )
            recent = st.session_state.get("solar_last_weather")
            if (recent is not None and recent[3:] == coordinates and
                    timedelta(0) <= datetime.now(timezone.utc) - recent[2] <= timedelta(minutes=15)):
                conditions = recent[:3]
                using_recent_weather = True

        if conditions is not None:
            ambient, irradiation = conditions[:2]
            loading.update(1)
            # The power model expects kW/m². Readings and history use W/m².
            weather = pd.DataFrame([{
                "IRRADIATION": irradiation / 1000,
                "AMBIENT_TEMPERATURE": ambient,
            }])
            # Estimate module temperature from ambient temperature and irradiance in W/m².
            module = ambient + (0.025 * irradiation)
            loading.update(2)
            features = weather.assign(
                MODULE_TEMPERATURE=module, HOUR=now.hour, MINUTE=now.minute,
                DAY=now.day, MONTH=now.month, DAY_OF_WEEK=now.weekday(),
            )
            try:
                prediction = float(model.predict(features)[0])
                if not isfinite(prediction):
                    raise ValueError("Invalid prediction")
                power = max(0.0, prediction)
            except (ValueError, TypeError, IndexError):
                st.error("Unable to calculate the current power prediction. Try refreshing the outlook.")
                return
            loading.update(3)
    if conditions is None:
        render_power_panel(now, "—", "Waiting for current weather")
        st.warning(f"Current weather is unavailable for {location.label}. Try again or use Manual prediction.")
        st.button("Retry weather", icon=":material/refresh:", key="retry_weather",
                  on_click=refresh_outlook, args=(coordinates,))
        return
    if power < 300:
        status = "Low generation"
    elif power < 700:
        status = "Moderate generation"
    else:
        status = "High generation"

    readings = (
        ("Ambient Temperature", f"{ambient:.1f} °C"),
        ("Solar Irradiance", f"{irradiation:.1f} W/m²"),
        ("Estimated Module Temperature", f"{module:.1f} °C"),
    )
    render_power_panel(now, f"{power:,.2f}", status)
    hour = overview_hour(conditions[2])
    last_saved_hour = st.session_state.get("solar_session_overview_hour")
    open_key = st.session_state.get("solar_overview_open_key")
    if not using_recent_weather and (open_key is not None or last_saved_hour != hour):
        if open_key is None and last_saved_hour is None:
            # The initial dashboard view opens without using the sidebar.
            open_key = f"overview:open:{uuid4()}"
            st.session_state.solar_overview_open_key = open_key
        if save_prediction(
            prediction_store, source="Overview", predicted_for=now, power=power,
            sunlight=irradiation, ambient=ambient, module=module,
            snapshot_key=open_key or f"overview:{hour.isoformat()}",
        ):
            st.session_state.solar_session_overview_hour = hour
            st.session_state.pop("solar_overview_open_key", None)
    retrieved = conditions[2].astimezone(LOCAL_TIME)
    if using_recent_weather:
        st.warning(f"Weather refresh failed. Showing readings retrieved at {retrieved:%I:%M %p}. "
                   "Try Refresh outlook again for current conditions.")
    weather_icon = (
        '<svg class="sc-weather-icon" viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        '<circle cx="11" cy="10" r="5"/>'
        '<path d="M11 1v2M11 17v2M2 10h2M18 10h2M4.6 3.6 6 5m10 10 1.4 1.4M4.6 16.4 6 15M16 5l1.4-1.4"/>'
        '<path d="M11 27h13a6 6 0 0 0 .3-12 8 8 0 0 0-15.1 1.6A5.3 5.3 0 0 0 11 27Z" '
        'class="sc-weather-cloud"/></svg>'
    )
    rows = "".join(
        f'<div class="sc-reading{css_class}"><span>{escape(label)}</span>'
        f'<div class="sc-reading-value">{weather_icon if css_class == " sc-weather" else ""}'
        f'<strong>{escape(value)}</strong></div></div>'
        for (label, value), css_class in zip(readings, (" sc-weather", " sc-solar", ""))
    )
    st.markdown(
        f'<div class="sc-readings">{rows}</div>'
        f'<p class="sc-source">Weather: Open-Meteo · {escape(location.label)} · '
        f'Checked {retrieved:%I:%M %p} PHT · Estimated power and module temperature</p>',
        unsafe_allow_html=True,
    )

    with st.expander("Prediction inputs"):
        st.dataframe(features, hide_index=True)


def select_page(label):
    st.session_state.solar_page = label
    st.session_state.solar_navigation_loading = label
    if label == "Overview":
        st.session_state.solar_overview_open_key = f"overview:open:{uuid4()}"


def toggle_sidebar_density():
    st.session_state.solar_sidebar_compact = not st.session_state.get("solar_sidebar_compact", False)


page = st.session_state.get("solar_page", "Overview")
if page == "Forecast history":
    page = "Prediction history"
elif page in ("Model performance", "About this"):
    page = "About"
if page not in {label for _, links in NAVIGATION_GROUPS for label, _ in links}:
    page = "Overview"
st.session_state.solar_page = page
compact = st.session_state.get("solar_sidebar_compact", False)

with st.sidebar, st.container(key="solar_sidebar_layout"):
    with st.container(
        key="solar_sidebar_brand", horizontal=True, wrap=False,
        horizontal_alignment="distribute", vertical_alignment="center",
    ):
        compact_class = " sc-brand-compact" if compact else ""
        st.html(
            f'<div class="sc-brand{compact_class}">'
            f'<img src="data:image/png;base64,{LOGO_DATA}" alt="SolarCast" width="40" height="40">'
            '<div class="sc-wordmark" aria-hidden="true">Solar<span>Cast</span></div></div>',
            width="content",
        )
        density_label = "Expand sidebar" if compact else "Compact sidebar"
        st.button(
            density_label,
            key="solar_sidebar_density",
            icon=":material/keyboard_double_arrow_right:" if compact else ":material/keyboard_double_arrow_left:",
            help=density_label,
            on_click=toggle_sidebar_density,
        )

    for group, links in NAVIGATION_GROUPS:
        with st.container(key=group):
            for label, icon in links:
                st.button(
                    label,
                    key=f"solar_nav_{label}",
                    icon=icon,
                    help=label if compact else None,
                    type="primary" if page == label else "secondary",
                    width="stretch",
                    on_click=select_page,
                    args=(label,),
                )
    render_sign_out(auth, auth_session)
    with st.container(key="solar_sidebar_appearance"):
        render_appearance_switch()
        weather_location = render_live_location()

# Keep the page calls compatible with renderers imported before a deployment update.
st.session_state.solar_weather_location = weather_location
pending_page = st.session_state.pop("solar_navigation_loading", None)
with PageLoading(page, enabled=page in loading_ui.PAGE_LOADERS and pending_page == page):
    if weather_location.unavailable and page in ("Overview", "Next-day forecast", "Weather"):
        st.warning(f"Can’t find your location. Showing weather for {weather_location.label}.")
    if page == "Overview":
        render_overview(weather_location)
    elif page == "Next-day forecast":
        render_forecast()
    elif page == "Weather":
        render_weather()
    elif page == "Prediction history":
        render_prediction_history(prediction_store)
    elif page == "Manual prediction":
        render_manual_prediction(prediction_store)
        render_prediction_history(prediction_store, source="Manual prediction")
    elif page == "Power history":
        render_history()
    elif page == "My Profile":
        render_profile(auth, auth_session)
    elif page == "Terms and Conditions":
        render_terms()
    elif page == "About":
        render_about()
