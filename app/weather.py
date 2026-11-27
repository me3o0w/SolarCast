"""Current conditions, hourly outlook, and seven-day weather for SolarCast."""

from base64 import b64encode
from datetime import datetime, timedelta
from html import escape
from math import isfinite
from pathlib import Path

import requests
import streamlit as st

from config import FORECAST_API_URL, LOCAL_TIME
from live_location import DEFAULT_LOCATION
from weather_client import get_weather_json


FORECAST_DAYS = 7
CURRENT_FIELDS = ("temperature_2m", "apparent_temperature", "weather_code", "is_day", "wind_speed_10m")
HOURLY_FIELDS = ("weather_code", "is_day", "temperature_2m", "precipitation_probability", "uv_index")
DAILY_FIELDS = ("weather_code", "temperature_2m_max", "temperature_2m_min", "precipitation_probability_max")
STYLES_PATH = Path(__file__).with_name("weather.css")
ICONS_PATH = Path(__file__).with_name("weather-icons.webp")
WEATHER_CONDITIONS = {
    0: "Clear",
    1: "Mostly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Freezing fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Heavy drizzle",
    56: "Light freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light showers",
    81: "Moderate showers",
    82: "Heavy showers",
    85: "Light snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorms",
    96: "Thunderstorms with hail",
    97: "Heavy thunderstorms",
    99: "Thunderstorms with heavy hail",
}


def weather_rows(series, fields):
    return {
        stamp: dict(zip(fields, values))
        for stamp, *values in zip(series["time"], *(series[field] for field in fields), strict=True)
    }


@st.cache_data(ttl=900, show_spinner=False)
def fetch_weather_outlook(first_day, latitude, longitude):
    dates = [first_day + timedelta(days=offset) for offset in range(FORECAST_DAYS)]
    payload = get_weather_json(
        FORECAST_API_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join(CURRENT_FIELDS),
            "hourly": ",".join(HOURLY_FIELDS),
            "daily": ",".join(DAILY_FIELDS),
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "timezone": "Asia/Manila",
            "start_date": dates[0].isoformat(),
            "end_date": dates[-1].isoformat(),
        },
    )
    if payload["daily"]["time"] != [day.isoformat() for day in dates]:
        raise ValueError("Weather response did not cover all seven forecast dates.")
    current = payload["current"]
    observed_at = datetime.fromisoformat(current["time"]).replace(tzinfo=LOCAL_TIME)
    hourly = weather_rows(payload["hourly"], HOURLY_FIELDS)
    daily = weather_rows(payload["daily"], DAILY_FIELDS)
    return current, observed_at, hourly, [(date, daily[date.isoformat()]) for date in dates]


def reading(value, unit="", decimals=0):
    if type(value) not in (float, int) or not isfinite(value):
        return "—"
    return f"{value:.{decimals}f}{unit}"


def weather_icon(code, is_day=1, *, describe=False):
    if code in (0, 1):
        icon = "moon" if is_day == 0 else "sun"
    elif code == 2:
        icon = "moon-cloud" if is_day == 0 else "sun-cloud"
    elif code == 3:
        icon = "cloud"
    elif code in (45, 48):
        icon = "fog"
    elif code in (71, 73, 75, 77, 85, 86):
        icon = "snow"
    elif code in (95, 96, 97, 99):
        icon = "storm"
    elif code in WEATHER_CONDITIONS:
        icon = "rain"
    else:
        icon = "unknown"

    label = WEATHER_CONDITIONS.get(code, "Unavailable")
    attributes = f'role="img" aria-label="{label}" title="{label}"' if describe else 'aria-hidden="true"'
    return f'<span class="sc-wx-icon sc-wx-icon-{icon}" {attributes}></span>'


def hourly_card(hour, entry):
    icon = weather_icon(entry.get("weather_code"), entry.get("is_day"), describe=True)
    temp = reading(entry.get("temperature_2m"), "°")
    label = hour.strftime("%I %p").lstrip("0")
    return (
        '<li class="sc-wx-hour">'
        f'<time datetime="{hour.isoformat()}">{label}</time>'
        f'{icon}<strong>{temp}</strong></li>'
    )


def daily_row(date, entry, today):
    code = entry.get("weather_code")
    label = WEATHER_CONDITIONS.get(code, "Unavailable")
    day_name = "Today" if date == today else date.strftime("%a")
    rain = reading(entry.get("precipitation_probability_max"), "%")
    high = reading(entry.get("temperature_2m_max"), "°")
    low = reading(entry.get("temperature_2m_min"), "°")
    return (
        f'<li class="sc-wx-day{" sc-wx-day-today" if date == today else ""}">'
        f'<time datetime="{date.isoformat()}"><strong>{day_name}</strong>'
        f'<small>{date:%b} {date.day}</small></time>'
        f'<span class="sc-wx-day-condition">{weather_icon(code)}<span>{label}</span></span>'
        f'<span class="sc-wx-rain" aria-label="Peak rain chance {rain}">{rain}</span>'
        f'<span class="sc-wx-range" aria-label="High {high}, low {low}">'
        f'<strong>{high}</strong><small>{low}</small></span></li>'
    )


def render_weather_dashboard(now, current, observed_at, hourly, daily, location_name):
    current_hour = now.replace(minute=0, second=0, microsecond=0)
    next_hour = current_hour + timedelta(hours=1)
    current_hour_weather = hourly.get(current_hour.strftime("%Y-%m-%dT%H:%M"), {})
    next_hour_weather = hourly.get(next_hour.strftime("%Y-%m-%dT%H:%M"), {})
    hours = [next_hour + timedelta(hours=offset) for offset in range(6)]
    hourly_cards = "".join(hourly_card(hour, hourly.get(hour.strftime("%Y-%m-%dT%H:%M"), {})) for hour in hours)
    daily_rows = "".join(daily_row(date, entry, now.date()) for date, entry in daily)

    code = current.get("weather_code")
    condition = WEATHER_CONDITIONS.get(code, "Conditions unavailable")
    current_temp = reading(current.get("temperature_2m"))
    current_icon = weather_icon(code, current.get("is_day"))
    night_class = " sc-wx-night" if current.get("is_day") == 0 else ""
    observed_time = observed_at.strftime("%I:%M %p").lstrip("0")
    details = (
        ("Feels like", reading(current.get("apparent_temperature"), " °C")),
        ("Wind", reading(current.get("wind_speed_10m"), " km/h", decimals=1)),
        ("Rain chance this hour", reading(next_hour_weather.get("precipitation_probability"), "%")),
        ("UV index", reading(current_hour_weather.get("uv_index"), decimals=1)),
    )
    readings = "".join(f'<div><dt>{label}</dt><dd>{value}</dd></div>' for label, value in details)
    first, last = daily[0][0], daily[-1][0]
    icon_data = b64encode(ICONS_PATH.read_bytes()).decode("ascii")

    st.html(STYLES_PATH)
    st.html(f"""
        <div class="sc-weather-dashboard" style="--sc-wx-sprite:url(data:image/webp;base64,{icon_data})">
            <div class="sc-wx-grid">
                <div class="sc-wx-today">
                    <section class="sc-wx-card sc-wx-current{night_class}" aria-labelledby="sc-wx-location">
                        <div class="sc-wx-current-copy">
                            <p class="sc-wx-date">{now:%A, %b} {now.day}</p>
                            <h2 id="sc-wx-location">{escape(location_name)}</h2>
                            <p class="sc-wx-temperature">{current_temp}<span>°C</span></p>
                            <p class="sc-wx-condition">{condition}</p>
                        </div>
                        {current_icon}
                    </section>
                    <section class="sc-wx-card" aria-labelledby="sc-wx-hourly-title">
                        <div class="sc-wx-card-heading">
                            <h2 id="sc-wx-hourly-title">Hourly forecast</h2>
                            <span>Next 6 hours · PHT</span>
                        </div>
                        <ol class="sc-wx-hours">{hourly_cards}</ol>
                    </section>
                    <section class="sc-wx-card" aria-labelledby="sc-wx-conditions-title">
                        <div class="sc-wx-card-heading">
                            <h2 id="sc-wx-conditions-title">Current conditions</h2>
                        </div>
                        <dl class="sc-wx-readings">{readings}</dl>
                    </section>
                </div>
                <section class="sc-wx-card sc-wx-week" aria-labelledby="sc-wx-week-title">
                    <div class="sc-wx-card-heading">
                        <h2 id="sc-wx-week-title">7-day forecast</h2>
                        <span>{first:%b} {first.day}–{last:%b} {last.day}</span>
                    </div>
                    <div class="sc-wx-week-labels" aria-hidden="true">
                        <span>Day</span><span>Conditions</span>
                        <span title="Peak hourly chance of precipitation">Rain</span><span>High / Low</span>
                    </div>
                    <ol class="sc-wx-days">{daily_rows}</ol>
                </section>
            </div>
            <p class="sc-wx-source"><time datetime="{observed_at.isoformat()}">Conditions as of {observed_time} PHT</time>
            <span aria-hidden="true"> · </span><a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">Open-Meteo</a></p>
        </div>
    """)


def render_weather():
    location = st.session_state.get("solar_weather_location", DEFAULT_LOCATION)
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.title("Weather", width="content")
        refresh = st.button("Refresh weather", key="refresh_daily_weather", icon=":material/refresh:")

    now = datetime.now(LOCAL_TIME)
    forecast_request = (now.date(), *location.coordinates)
    if refresh:
        fetch_weather_outlook.clear(*forecast_request)

    try:
        with st.spinner("Checking the weather forecast..."):
            outlook = fetch_weather_outlook(*forecast_request)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        st.warning(f"Weather is unavailable for {location.label}. Try Refresh weather again in a moment.")
        return

    render_weather_dashboard(now, *outlook, location_name=location.label)
