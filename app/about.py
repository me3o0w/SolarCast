"""A short introduction to SolarCast and its main features."""

import streamlit as st

from model_info import render_model_info


def render_about():
    st.title("About")
    st.subheader("SolarCast")
    st.write(
        "SolarCast helps you explore solar power generation using weather data, "
        "machine-learning estimates, and historical records."
    )

    forecast_column, history_column = st.columns(2)
    with forecast_column, st.container(border=True):
        st.subheader("Forecast and predict")
        st.markdown(
            "- View the current solar generation outlook.\n"
            "- Explore next-day power and energy estimates.\n"
            "- Try your own weather inputs with manual prediction."
        )
    with history_column, st.container(border=True):
        st.subheader("Review and compare")
        st.markdown(
            "- Compare saved Overview runs in Prediction history.\n"
            "- Find saved manual runs on the Manual prediction page.\n"
            "- Review recorded power history.\n"
            "- Check model performance and download next-day forecasts."
        )

    st.subheader("How it works")
    st.write(
        "Weather comes from Open-Meteo. A temperature model estimates solar-panel "
        "temperature, and a Gradient Boosting Regression model estimates AC power."
    )
    st.caption("Forecasts are estimates, not measured output. See Terms and Conditions for usage details.")

    render_model_info()
