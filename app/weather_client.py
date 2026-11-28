"""Bounded weather requests shared by current conditions and forecasts."""

import math
from time import sleep

import requests

from config import FORECAST_API_URL, LATITUDE, LONGITUDE


def _rate_limit_retry_delay(response):
    retry_after = response.headers.get("Retry-After")
    if retry_after is not None:
        try:
            delay = int(retry_after)
        except ValueError:
            return None
        return delay if 0 <= delay <= 2 else None

    # Open-Meteo reports a full request queue separately from quota exhaustion.
    try:
        payload = response.json()
    except ValueError:
        return None
    if isinstance(payload, dict) and payload.get("reason") == "Too many concurrent requests":
        return 1
    return None


def get_weather_json(url, params=None):
    """Retry transient failures once, honoring short retry delays from the weather service."""
    for attempt in range(2):
        try:
            response = requests.get(url, params=params, timeout=(4, 8))
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("error"):
                raise ValueError("Weather service returned an invalid response.")
            return payload
        except requests.HTTPError as error:
            status = error.response.status_code if error.response is not None else None
            if attempt:
                raise
            if status == 429:
                delay = _rate_limit_retry_delay(error.response)
                if delay is None:
                    raise
                sleep(delay)
            elif status not in (500, 502, 503, 504):
                raise
        except (requests.Timeout, requests.ConnectionError):
            if attempt:
                raise


def get_current_conditions(latitude=LATITUDE, longitude=LONGITUDE):
    current = get_weather_json(
        FORECAST_API_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,shortwave_radiation",
            "timezone": "Asia/Manila",
        },
    )["current"]
    temperature = current["temperature_2m"]
    radiation = current["shortwave_radiation"]
    if (isinstance(temperature, bool) or isinstance(radiation, bool) or
            temperature is None or radiation is None):
        raise ValueError("Current weather readings are missing.")
    temperature, radiation = float(temperature), float(radiation)
    if not math.isfinite(temperature) or not math.isfinite(radiation) or radiation < 0:
        raise ValueError("Current weather readings are invalid.")
    return temperature, radiation
