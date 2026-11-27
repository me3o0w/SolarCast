"""Exercise the actual refresh and retry buttons without network or intro delays."""

from pathlib import Path
import importlib
from datetime import datetime, timedelta, timezone
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import requests
import streamlit as st
from streamlit.testing.v1 import AppTest


APP_DIR = Path(__file__).resolve().parents[1] / "app"


class RefreshTests(unittest.TestCase):
    def test_refresh_and_retry_fetch_weather_without_intro_delays(self):
        models = SimpleNamespace(
            model=Mock(predict=Mock(return_value=[500.0])),
            module_temp_model=Mock(predict=Mock(return_value=[35.0])),
        )
        response = Mock()
        response.json.return_value = {
            "current": {"temperature_2m": 30.0, "shortwave_radiation": 600.0}
        }
        with patch.dict(sys.modules, model_loader=models), patch.object(
            sys, "path", [str(APP_DIR), *sys.path]
        ), patch("requests.get", return_value=response) as get:
            loading = importlib.import_module("loading")
            with patch.object(loading, "sleep") as sleep, patch(
                "importlib.reload", side_effect=lambda module: module
            ), patch(
                "prediction_history.save_prediction", return_value=True
            ) as save, patch(
                "prediction_history.overview_hour", return_value=datetime(2026, 11, 19, tzinfo=timezone.utc)
            ) as hour, patch("auth.configured_auth") as configure:
                from auth import AuthSession

                auth = configure.return_value
                auth.project_url = "https://example.supabase.co"
                auth.key = "sb_publishable_test"
                auth.sign_in.return_value = AuthSession(
                    "test@example.com", "access", "refresh",
                    int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
                )
                self.check_refresh_buttons(get, sleep, save, hour, models.model, auth)

    def check_refresh_buttons(self, get, sleep, save, hour, model, auth):
            from config import LATITUDE, LONGITUDE

            st.cache_data.clear()
            app = AppTest.from_file(str(APP_DIR / "app.py"), default_timeout=15).run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.title[0].value, "Sign in")
            self.assertFalse(app.sidebar.button)
            app.text_input[0].set_value("test@example.com")
            app.text_input[1].set_value("test-password")
            app.button[0].click().run()
            auth.sign_in.assert_called_once_with("test@example.com", "test-password")
            self.assertEqual(len(app.exception), 0)
            self.assertTrue(app.sidebar.button(key="solar_nav_Overview"))
            self.assertIn("Sign out", [button.label for button in app.sidebar.button])
            self.assertTrue(sleep.called, "Opening the app should play the intro")
            self.assertEqual(get.call_count, 1)
            self.assertEqual(save.call_count, 1)
            self.assertEqual(save.call_args.kwargs["source"], "Overview")
            opening_hour = hour.return_value
            first_open_key = save.call_args.kwargs["snapshot_key"]
            self.assertTrue(first_open_key.startswith("overview:open:"))
            store = save.call_args.args[0]
            self.assertTrue(store.endpoint.endswith("/solarcast_account_predictions"))
            self.assertEqual(store.headers["Authorization"], "Bearer access")
            self.assertEqual(save.call_args.kwargs["sunlight"], 600.)
            predicted_for = save.call_args.kwargs["predicted_for"]
            self.assertEqual(predicted_for.utcoffset(), timedelta(hours=8))
            features = model.predict.call_args.args[0].iloc[0]
            self.assertAlmostEqual(features.IRRADIATION, .6)
            self.assertEqual(features.MODULE_TEMPERATURE, 45.)
            self.assertEqual(features.HOUR, predicted_for.hour)

            for expected_calls in (2, 3):
                sleep.reset_mock()
                app.button(key="refresh_weather").click().run()
                self.assertEqual(len(app.exception), 0)
                self.assertEqual(get.call_count, expected_calls)
                sleep.assert_called_once()
                self.assertLessEqual(sleep.call_args.args[0], 1.2)

            sleep.reset_mock()
            app.run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(get.call_count, 3)
            self.assertEqual(save.call_count, 1)
            sleep.assert_not_called()

            get.side_effect = requests.RequestException("Weather unavailable")
            app.button(key="refresh_weather").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertIn("Showing readings retrieved", app.warning[0].value)
            self.assertEqual(save.call_count, 1)
            sleep.assert_called_once()

            # Expired readings must not masquerade as current weather.
            sleep.reset_mock()
            app.session_state["solar_last_weather"] = (
                30., 600., datetime.now(timezone.utc) - timedelta(minutes=16), LATITUDE, LONGITUDE,
            )
            app.button(key="refresh_weather").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertIn("Current weather is unavailable", app.warning[0].value)
            sleep.assert_called_once()

            sleep.reset_mock()
            get.side_effect = None
            hour.return_value += timedelta(hours=1)
            app.button(key="retry_weather").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(get.call_count, 6)
            self.assertEqual(save.call_count, 2)
            self.assertEqual(save.call_args.kwargs["snapshot_key"], f"overview:{hour.return_value.isoformat()}")
            sleep.assert_called_once()
            self.assertTrue(app.session_state["solar_intro_shown"])

            app.button(key="solar_nav_About").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.title[0].value, "About")
            self.assertIn("Model performance", [heading.value for heading in app.subheader])
            self.assertEqual(
                {metric.label: metric.value for metric in app.metric},
                {"R² Score": "0.5543", "RMSE": "216.02", "MAE": "81.31"},
            )
            self.assertNotIn("Model performance", [button.label for button in app.sidebar.button])
            page_open_keys = {first_open_key}
            for expected_saves in (3, 4):
                sleep.reset_mock()
                app.button(key="solar_nav_Overview").click().run()
                self.assertEqual(len(app.exception), 0)
                sleep.assert_called_once()
                self.assertLessEqual(sleep.call_args.args[0], 1.2)
                self.assertEqual(get.call_count, 6)
                self.assertEqual(save.call_count, expected_saves)
                open_key = save.call_args.kwargs["snapshot_key"]
                self.assertTrue(open_key.startswith("overview:open:"))
                self.assertNotIn(open_key, page_open_keys)
                page_open_keys.add(open_key)

            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(save.call_count, 4)

            # A recent fallback from the previous city cannot be shown as local weather.
            get.side_effect = requests.RequestException("Weather unavailable")
            app.session_state["solar_last_weather"] = (30., 600., datetime.now(timezone.utc), 8.4542, 124.6319)
            app.button(key="refresh_weather").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertIn("unavailable for Cabadbaran City", app.warning[0].value)

            get.side_effect = None
            model.predict.return_value = [float("nan")]
            hour.return_value += timedelta(hours=1)
            app.button(key="refresh_weather").click().run()
            self.assertFalse(app.exception)
            self.assertIn("Unable to calculate", app.error[0].value)
            self.assertEqual(save.call_count, 4)

            app.sidebar.button(key="solar_sign_out").click().run()
            auth.sign_out.assert_called_once_with(auth.sign_in.return_value)
            self.assertFalse(app.exception)
            self.assertEqual(app.title[0].value, "Sign in")
            self.assertFalse(app.sidebar.button)

            # Opening the same account in the same hour creates a separate entry.
            hour.return_value = opening_hour
            model.predict.return_value = [500.0]
            save.return_value = False
            app.text_input[0].set_value("test@example.com")
            app.text_input[1].set_value("test-password")
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(save.call_count, 5)
            second_open_key = save.call_args.kwargs["snapshot_key"]
            self.assertTrue(second_open_key.startswith("overview:open:"))
            self.assertNotIn(second_open_key, page_open_keys)

            # A failed save retries under the same key and then stops saving for that hour.
            save.return_value = True
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(save.call_count, 6)
            self.assertEqual(save.call_args.kwargs["snapshot_key"], second_open_key)
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(save.call_count, 6)

            # A location update and a manual refresh both use the current device coordinates.
            live = SimpleNamespace(position={"coordinates": [8.612, 124.812], "name": "Jasaan"})
            with patch("live_location._location_control", return_value=live):
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["solar_last_weather"][3:], (8.612, 124.812))
                self.assertTrue(any("Jasaan" in item.value for item in app.markdown))

                live.position = {"coordinates": [8.456, 124.631]}
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["solar_last_weather"][3:], (8.456, 124.631))
                self.assertTrue(any("8.456°, 124.631°" in item.value for item in app.markdown))
                calls = get.call_count
                app.button(key="refresh_weather").click().run()
                self.assertEqual(get.call_count, calls + 1)
                params = get.call_args.kwargs["params"]
                self.assertEqual((params["latitude"], params["longitude"]), (8.456, 124.631))

                live.position = {"unavailable": True}
                app.run()
                self.assertFalse(app.exception)
                self.assertIn("Can’t find your location", app.warning[0].value)
                self.assertEqual(app.session_state["solar_last_weather"][3:], (LATITUDE, LONGITUDE))

                live.position = {"coordinates": [8.456, 124.631], "name": "Cagayan de Oro"}
                with patch("weather.fetch_weather_outlook", return_value=()) as outlook, patch(
                    "weather.render_weather_dashboard"
                ) as dashboard:
                    app.sidebar.button(key="solar_nav_Weather").click().run()
                    self.assertFalse(app.exception)
                    outlook.assert_called_once()
                    self.assertEqual(outlook.call_args.args[1:], (8.456, 124.631))
                    self.assertEqual(dashboard.call_args.kwargs["location_name"], "Cagayan de Oro")

                # A running deployment may still have the original zero-argument renderers imported.
                with patch("weather.render_weather", side_effect=lambda: None) as weather_page, patch(
                    "forecast.render_forecast", side_effect=lambda: None
                ) as forecast_page:
                    app.run()
                    self.assertFalse(app.exception)
                    weather_page.assert_called_once_with()
                    app.sidebar.button(key="solar_nav_Next-day forecast").click().run()
                    self.assertFalse(app.exception)
                    forecast_page.assert_called_once_with()
            st.cache_data.clear()


if __name__ == "__main__":
    unittest.main()
