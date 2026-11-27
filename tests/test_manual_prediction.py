"""Simplified manual inputs preserve model units and valid calendar features."""

from datetime import date, datetime, time, timezone
from pathlib import Path
import sys
from time import time as current_time
import unittest
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import manual_pred
from auth import AuthSession, SESSION_KEY, SupabaseAuth


class ManualPredictionTests(unittest.TestCase):
    def setUp(self):
        self.power = Mock(predict=Mock(return_value=[500.0]))
        self.temperature = Mock(predict=Mock(return_value=[42.0]))
        for name, value in (("model", self.power), ("module_temp_model", self.temperature)):
            replacement = patch.object(manual_pred, name, value)
            replacement.start()
            self.addCleanup(replacement.stop)

    def app(self):
        app = AppTest.from_string("from manual_pred import render_manual_prediction\nrender_manual_prediction()").run()
        self.assertEqual(len(app.exception), 0)
        self.power.predict.assert_not_called()
        return app

    def test_date_time_and_sunlight_are_converted_for_models(self):
        app = self.app()
        app.date_input(key="manual_date").set_value(date(2028, 2, 29))
        app.time_input(key="manual_time").set_value(time(14, 30))
        app.number_input(key="manual_sunlight").set_value(650.0)
        app.button(key="manual_prediction_button").click().run()
        self.assertEqual(len(app.exception), 0)
        features = self.power.predict.call_args.args[0].iloc[0]
        self.assertAlmostEqual(features.IRRADIATION, .65)
        self.assertEqual(features.MODULE_TEMPERATURE, 42)
        self.assertEqual((features.HOUR, features.MINUTE, features.DAY, features.MONTH, features.DAY_OF_WEEK),
                         (14, 30, 29, 2, 1))
        self.temperature.predict.assert_called_once()
        self.assertEqual(app.metric[0].value, "500.00")

    def test_optional_measured_panel_temperature_skips_estimation(self):
        app = self.app()
        app.number_input(key="manual_module_temperature").set_value(38.5)
        app.button(key="manual_prediction_button").click().run()
        self.assertEqual(len(app.exception), 0)
        self.temperature.predict.assert_not_called()
        self.assertEqual(self.power.predict.call_args.args[0].MODULE_TEMPERATURE.iloc[0], 38.5)

    def test_completed_manual_prediction_saves_to_configured_store(self):
        with patch.object(manual_pred, "save_prediction", return_value=True) as save:
            app = AppTest.from_string(
                "from manual_pred import render_manual_prediction\n"
                "render_manual_prediction('prediction store')"
            ).run()
            save.assert_not_called()
            app.date_input(key="manual_date").set_value(date(2024, 1, 15))
            app.button(key="manual_prediction_button").click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(save.call_args.args, ("prediction store",))
            self.assertEqual(save.call_args.kwargs["source"], "Manual prediction")
            self.assertEqual(save.call_args.kwargs["predicted_for"].isoformat(), "2024-01-15T12:00:00+08:00")
            self.assertEqual(save.call_args.kwargs["power"], 500.)
            self.assertIn("Saved to Manual prediction history.", [caption.value for caption in app.caption])

    def test_saved_prediction_follows_the_account_across_sessions(self):
        entry_point = Path(manual_pred.__file__).with_name("app.py")
        auth = SupabaseAuth("https://example.supabase.co", "sb_publishable_test", redirect_url="http://localhost:8501")
        expires_at = int(current_time()) + 3600
        previous_run = {
            "predicted_for": "2024-01-15T04:00:00Z", "saved_at": "2024-01-15T04:00:00Z",
            "sunlight": 600.0, "air_temperature": 30.0, "panel_temperature": 40.0,
        }
        saved_rows = [
            dict(previous_run, id=1, source="Overview", predicted_power=275.0),
            dict(previous_run, id=2, source="Manual prediction", predicted_power=400.0),
        ]

        def request(method, url, *, headers, params, json, **kwargs):
            self.assertTrue(url.endswith("/solarcast_account_predictions"))
            self.assertEqual(headers["apikey"], "sb_publishable_test")
            if method == "POST":
                self.assertEqual(headers["Authorization"], "Bearer original-token")
                self.assertNotIn("browser_key", json)
                self.assertNotIn("owner_id", json)
                self.assertEqual(params["on_conflict"], "owner_id,snapshot_key")
                self.assertIn("missing=default", headers["Prefer"])
                saved_rows.append(dict(json, id=3, saved_at=datetime.now(timezone.utc).isoformat()))
                return Mock(status_code=201, json=Mock(return_value=[{"id": 3}]))
            self.assertEqual(method, "GET")
            token = headers["Authorization"]
            self.assertIn(token, {"Bearer original-token", "Bearer renewed-token", "Bearer other-token"})
            source_filter = params["source"]
            self.assertIn(source_filter, {"eq.Overview", "eq.Manual prediction"})
            rows = []
            if token != "Bearer other-token" and params["offset"] == 0:
                rows = [row for row in saved_rows if f"eq.{row['source']}" == source_filter]
            return Mock(status_code=200, json=Mock(return_value=rows))

        with (
            patch("loading.sleep"),
            patch("importlib.reload", side_effect=lambda module: module),
            patch("supabase_store.requests.request", side_effect=request),
            patch("auth.configured_auth", return_value=auth),
        ):
            app = AppTest.from_file(str(entry_point))
            app.session_state[SESSION_KEY] = AuthSession("test@example.com", "original-token", "refresh", expires_at)
            app.session_state["solar_page"] = "Manual prediction"
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(app.dataframe[0].value["Predicted AC power"].tolist(), [400.0])
            app.button(key="manual_prediction_button").click().run()
            self.assertFalse(app.exception)
            self.assertIn("Saved to Manual prediction history.", [caption.value for caption in app.caption])
            self.assertEqual(len(saved_rows), 3)
            self.assertEqual(app.dataframe[0].value["Predicted AC power"].tolist(), [500.0, 400.0])

            new_session = AppTest.from_file(str(entry_point))
            new_session.session_state[SESSION_KEY] = AuthSession("test@example.com", "renewed-token", "refresh", expires_at)
            new_session.session_state["solar_page"] = "Manual prediction"
            new_session.run()
            self.assertFalse(new_session.exception)
            self.assertEqual(new_session.dataframe[0].value["Predicted AC power"].tolist(), [500.0, 400.0])
            new_session.sidebar.button(key="solar_nav_Prediction history").click().run()
            self.assertFalse(new_session.exception)
            self.assertEqual(new_session.dataframe[0].value["Predicted AC power"].tolist(), [275.0])

            other_session = AppTest.from_file(str(entry_point))
            other_session.session_state[SESSION_KEY] = AuthSession("other@example.com", "other-token", "refresh", expires_at)
            other_session.session_state["solar_page"] = "Manual prediction"
            other_session.run()
            self.assertFalse(other_session.exception)
            self.assertEqual(other_session.info[0].value, "No saved manual predictions yet.")
            self.assertFalse(other_session.dataframe)

    def test_negative_and_invalid_model_outputs(self):
        for output in (-10., float("nan")):
            self.power.predict.reset_mock()
            self.power.predict.return_value = [output]
            app = self.app()
            app.button(key="manual_prediction_button").click().run()
            self.assertEqual(len(app.exception), 0)
            if output == -10.:
                self.assertEqual(app.metric[0].value, "0.00")
            else:
                self.assertEqual(len(app.metric), 0)
                self.assertIn("Unable to calculate", app.error[0].value)


if __name__ == "__main__":
    unittest.main()
