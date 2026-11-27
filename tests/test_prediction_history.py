from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from time import time
import unittest
from unittest.mock import Mock, patch

import pyarrow as pa
from streamlit.testing.v1 import AppTest

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))
from auth import AuthSession, SESSION_KEY, SupabaseAuth


class PredictionHistoryTests(unittest.TestCase):
    def test_account_history_compares_latest_hourly_predictions_in_manila_time(self):
        prediction = {
            "predicted_for": "2026-11-18T08:00:00Z",
            "sunlight": 600,
            "air_temperature": 30,
            "panel_temperature": 40,
        }
        history = [
            dict(prediction, id=3, saved_at="2026-11-18T08:15:00Z", predicted_power=500),
            dict(prediction, id=1, saved_at="2026-11-18T08:10:00Z", predicted_power=300),
            dict(prediction, id=4, saved_at="2026-11-15T16:00:00Z", predicted_power=200),
            dict(prediction, id=5, saved_at="2026-11-15T15:59:59Z", predicted_power=100),
        ]
        auth = SupabaseAuth("https://example.supabase.co", "sb_publishable_test", redirect_url="http://localhost:8501")
        responses = [Mock(status_code=200, json=Mock(return_value=rows)) for rows in (history, [])]

        with (
            patch("auth.configured_auth", return_value=auth),
            patch("supabase_store.requests.request", side_effect=responses) as request,
            patch("prediction_history.datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = datetime(2026, 11, 21, 17, tzinfo=timezone.utc)
            app = AppTest.from_file(str(APP_DIR / "app.py"))
            app.session_state[SESSION_KEY] = AuthSession(
                "test@example.com", "access", "refresh", int(time()) + 3600,
            )
            app.session_state["solar_page"] = "Prediction history"
            app.run()

        self.assertFalse(app.exception)
        self.assertEqual(request.call_count, 2)
        for call in request.call_args_list:
            self.assertTrue(call.args[1].endswith("/solarcast_account_predictions"))
            self.assertEqual(call.kwargs["headers"]["apikey"], "sb_publishable_test")
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer access")
            self.assertEqual(call.kwargs["params"]["source"], "eq.Overview")
            self.assertNotIn("browser_key", call.kwargs["params"])

        chart = app.get("vega_lite_chart")[0].proto
        line = json.loads(chart.spec)["layer"][0]
        self.assertEqual(line["mark"]["type"], "line")
        self.assertEqual(line["encoding"]["color"]["field"], "prediction_date")
        axis = line["encoding"]["x"]["axis"]
        self.assertFalse(axis["grid"])
        self.assertEqual(axis["format"], "%-I %p")
        self.assertEqual([(tick["date"], tick["hours"]) for tick in axis["values"]], [(16, 0), (18, 16)])
        plotted = pa.ipc.open_stream(chart.datasets[0].data.data).read_all()
        self.assertEqual(plotted.column("id").to_pylist(), [3, 4])
        self.assertEqual(
            plotted.column("chart_time").to_pylist(),
            ["2026-11-18T16:00:00.000000Z", "2026-11-16T00:00:00.000000Z"],
        )
        self.assertEqual(plotted.column("prediction_date").to_pylist(), ["2026-11-18", "2026-11-18"])
        saved = app.dataframe[0].value
        self.assertEqual(saved["Predicted AC power"].tolist(), [500, 300, 200, 100])
        self.assertEqual(saved["Time"].tolist()[:2], ["18 Nov 2026, 04:15 PM", "18 Nov 2026, 04:10 PM"])
        self.assertEqual(saved.iloc[0]["Prediction for"], "18 Nov 2026, 04:00 PM")
