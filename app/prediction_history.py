"""Prediction records and their comparison chart."""

from datetime import datetime, timezone
from uuid import uuid4

import altair as alt
import pandas as pd
import streamlit as st

from supabase_store import StoreError


SESSION_PREDICTIONS_KEY = "solar_session_predictions"
COMPARISON_DAYS = 7
LOCAL_TIMEZONE = "Asia/Manila"
FIELDS = {
    "saved_at": "Time",
    "predicted_for": "Prediction for",
    "predicted_power": "Predicted AC power",
    "sunlight": "Sunlight (W/m²)",
    "air_temperature": "Air temperature (°C)",
    "panel_temperature": "Panel temperature (°C)",
}


def overview_hour(weather_fetched_at):
    return weather_fetched_at.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)


def save_prediction(store=None, *, source, predicted_for, power, sunlight, ambient, module, weather_fetched_at=None):
    snapshot_key = (
        f"overview:{overview_hour(weather_fetched_at).isoformat()}"
        if weather_fetched_at is not None else f"manual:{uuid4()}"
    )
    record = {
        "snapshot_key": snapshot_key, "source": source, "predicted_for": predicted_for.isoformat(),
        "predicted_power": float(power), "sunlight": float(sunlight),
        "air_temperature": float(ambient), "panel_temperature": float(module),
    }
    if store is None:
        records = st.session_state.setdefault(SESSION_PREDICTIONS_KEY, {})
        if snapshot_key not in records:
            records[snapshot_key] = {"id": len(records) + 1, "saved_at": datetime.now(timezone.utc).isoformat(), **record}
        return True

    try:
        store.save_prediction(record)
    except StoreError as error:
        st.warning(f"The prediction is ready but could not be saved. {error}")
        return False
    return True


def render_prediction_history(store=None):
    st.title("Prediction history")
    if store is None:
        st.caption("Predictions are saved for this session.")
        rows = list(reversed(st.session_state.get(SESSION_PREDICTIONS_KEY, {}).values()))
    else:
        try:
            rows = store.list(columns=("id", *FIELDS), order="saved_at.desc,id.desc")
        except StoreError as error:
            st.error(str(error))
            return
    if not rows:
        st.info("No saved predictions yet. Open Overview or run a Manual prediction to save one.")
        return

    history = pd.DataFrame(rows)
    for column in ("saved_at", "predicted_for"):
        history[column] = pd.to_datetime(history[column], utc=True, format="ISO8601").dt.tz_convert(LOCAL_TIMEZONE)
    history = history.sort_values(["saved_at", "id"], ascending=False)
    history["saved_at"] = history["saved_at"].dt.floor("h")
    hourly_results = history.drop_duplicates(subset="saved_at").copy()
    hourly_results["prediction_date"] = hourly_results["predicted_for"].dt.strftime("%Y-%m-%d")
    today = pd.Timestamp(datetime.now(timezone.utc)).tz_convert(LOCAL_TIMEZONE).normalize()
    end = today + pd.Timedelta(days=1)
    start = end - pd.Timedelta(days=COMPARISON_DAYS)
    recent = hourly_results["saved_at"].between(start, end, inclusive="left")
    # Use a UTC chart scale for Manila wall time so the axis is independent of the browser time zone.
    hourly_results["chart_time"] = hourly_results["saved_at"].dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    for column in ("saved_at", "predicted_for"):
        hourly_results[column] = hourly_results[column].dt.strftime("%d %b %Y, %I:%M %p")
    st.caption(f"Times shown in {LOCAL_TIMEZONE}")

    render_comparison(hourly_results.loc[recent, ["id", *FIELDS, "prediction_date", "chart_time"]].copy())

    st.subheader("Saved results")
    st.dataframe(
        hourly_results[["prediction_date", *FIELDS]].rename(columns={"prediction_date": "Prediction date", **FIELDS}),
        hide_index=True,
    )


def render_comparison(comparison):
    st.subheader("Compare predictions")
    st.caption(f"Latest saved prediction each hour · Last {COMPARISON_DAYS} days, including today")
    if comparison.empty:
        st.info(f"No predictions saved in the last {COMPARISON_DAYS} days.")
        return

    saved_hours = pd.to_datetime(comparison["chart_time"], utc=True).sort_values()
    times = [
        alt.DateTime(year=slot.year, month=slot.month, date=slot.day, hours=slot.hour, utc=True)
        for slot in saved_hours
    ]
    time_scale = alt.Scale(type="utc", nice=False, padding=18)
    power_scale = alt.Scale(zero=True)
    if comparison["predicted_power"].max() == 0:
        power_scale.domain = [0, 1]
    comparison["hours_in_series"] = comparison.groupby("prediction_date")["chart_time"].transform("nunique")
    chart = alt.Chart(alt.InlineData(values=comparison.to_dict("records"))).encode(
        x=alt.X("chart_time:T", title="Time saved (PHT)", scale=time_scale, axis=alt.Axis(
            values=times, format="%-I %p", grid=False, labelOverlap="greedy",
        )),
        y=alt.Y("predicted_power:Q", title=FIELDS["predicted_power"], scale=power_scale,
                axis=alt.Axis(grid=True, tickCount=9, format="~s")),
        order=[alt.Order("chart_time:T"), alt.Order("id:Q")],
        color=alt.Color(
            "prediction_date:N", title="Prediction date",
            legend=alt.Legend(orient="top"),
        ),
        tooltip=[
            alt.Tooltip(f"{field}:N", title=FIELDS[field])
            for field in ("predicted_for", "saved_at")
        ] + [
            alt.Tooltip(f"{field}:Q", title=FIELDS[field], format=",.2f")
            for field in ("predicted_power", "sunlight", "air_temperature", "panel_temperature")
        ],
    )
    lines = chart.mark_line(strokeWidth=2)
    hover = alt.selection_point(fields=["id"], nearest=True, on="pointerover", clear="pointerout", empty=False)
    points = chart.mark_circle(size=42).encode(
        opacity=alt.when(hover).then(alt.value(1)).when(
            alt.datum.hours_in_series == 1
        ).then(alt.value(1)).otherwise(alt.value(0)),
    ).add_params(hover)
    comparison_chart = (lines + points).properties(height=320).configure_view(
        stroke=None,
    ).configure_axis(domain=False, ticks=False, labelPadding=12)
    st.altair_chart(comparison_chart, width="stretch")
