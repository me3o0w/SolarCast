"""Use browser geolocation as the weather location for this dashboard session."""

from typing import NamedTuple

import streamlit as st

from config import LATITUDE, LONGITUDE, WEATHER_LOCATION_NAME


class WeatherLocation(NamedTuple):
    coordinates: tuple[float, float]
    label: str
    unavailable: bool = False


DEFAULT_LOCATION = WeatherLocation((LATITUDE, LONGITUDE), WEATHER_LOCATION_NAME)

_location_control = st.components.v2.component(
    "solarcast_live_location",
    isolate_styles=False,
    html='<p class="sc-location-status" role="status"></p>',
    js="""
    const mountedControls = new WeakMap();
    const geocodingUrl = "https://api.bigdatacloud.net/data/reverse-geocode-client";

    export default function ({ parentElement, data, setStateValue }) {
        // Streamlit can re-execute the renderer while the same control stays mounted.
        const mounted = mountedControls.get(parentElement);
        if (mounted) return mounted;

        const status = parentElement.querySelector(".sc-location-status");
        let watchId = null;
        let position = null;
        let placeRequest = null;

        function clearWatch() {
            if (watchId !== null) navigator.geolocation.clearWatch(watchId);
            watchId = null;
        }

        function useFallback() {
            if (position?.unavailable) return;
            placeRequest?.abort();
            position = { unavailable: true };
            setStateValue("position", position);
            status.textContent = data.fallbackName;
        }

        async function showPlace(coordinates) {
            placeRequest?.abort();
            const request = new AbortController();
            placeRequest = request;
            const [latitude, longitude] = coordinates;
            const coordinateLabel = `${latitude.toFixed(3)}°, ${longitude.toFixed(3)}°`;
            position = { coordinates };
            setStateValue("position", position);
            status.textContent = "Finding place name…";

            const query = new URLSearchParams({ latitude, longitude, localityLanguage: "en" });
            const timeout = setTimeout(() => request.abort(), 4000);
            let name;
            try {
                const response = await fetch(`${geocodingUrl}?${query}`, {
                    signal: request.signal, referrerPolicy: "no-referrer",
                });
                if (response.ok) {
                    const place = await response.json();
                    name = [place.city, place.locality]
                        .find(value => typeof value === "string" && value.trim())?.trim();
                }
            } catch {
                // Weather can still use the coordinates when the name lookup fails.
            } finally {
                clearTimeout(timeout);
                if (placeRequest === request) placeRequest = null;
            }

            if (position?.coordinates !== coordinates || !status.isConnected) return;
            if (name) {
                position = { coordinates, name };
                setStateValue("position", position);
            }
            status.textContent = name || coordinateLabel;
        }

        function startLocation() {
            if (!window.isSecureContext || !navigator.geolocation) {
                useFallback();
                return;
            }

            const id = navigator.geolocation.watchPosition(
                ({ coords }) => {
                    if (watchId !== id) return;
                    const { latitude, longitude } = coords;
                    const next = [Number(latitude.toFixed(3)), Number(longitude.toFixed(3))];
                    const previous = position?.coordinates;
                    if (previous) {
                        const latitudeChange = next[0] - previous[0];
                        const longitudeChange = ((next[1] - previous[1] + 540) % 360) - 180;
                        const longitudeScale = Math.cos(latitude * Math.PI / 180);
                        // Ignore movement under about 220 m to limit weather requests from GPS jitter.
                        if (Math.hypot(latitudeChange, longitudeChange * longitudeScale) < 0.002) return;
                    }
                    void showPlace(next);
                },
                ({ code }) => {
                    if (watchId !== id) return;
                    if (code === 1) clearWatch();
                    useFallback();
                },
                { enableHighAccuracy: true, maximumAge: 10000, timeout: 15000 },
            );
            watchId = id;
            status.textContent = "Finding your location. BigDataCloud looks up the place name using your coordinates.";
        }

        const cleanup = () => {
            // Streamlit can clean up a superseded render while the sidebar is still mounted.
            if (status.isConnected) return;
            clearWatch();
            placeRequest?.abort();
            mountedControls.delete(parentElement);
        };
        mountedControls.set(parentElement, cleanup);
        startLocation();
        return cleanup;
    }
    """,
)


def render_live_location() -> WeatherLocation:
    result = _location_control(
        key="solar_live_location", data={"fallbackName": DEFAULT_LOCATION.label},
        default={"position": None}, on_position_change=lambda: None,
    )
    position = result.position
    if not isinstance(position, dict):
        return DEFAULT_LOCATION
    if position.get("unavailable") is True:
        return DEFAULT_LOCATION._replace(unavailable=True)
    coordinates = position.get("coordinates")
    if isinstance(coordinates, list) and len(coordinates) == 2:
        latitude, longitude = coordinates
        if (type(latitude) in (int, float) and -90 <= latitude <= 90 and
                type(longitude) in (int, float) and -180 <= longitude <= 180):
            name = position.get("name")
            label = name.strip() if isinstance(name, str) else ""
            return WeatherLocation((latitude, longitude), label or f"{latitude:.3f}°, {longitude:.3f}°")
    return DEFAULT_LOCATION
