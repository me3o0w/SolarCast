"""A short introduction to SolarCast, its developers, and its main features."""

import streamlit as st

from model_info import render_model_info


def render_about():
    st.title("About")
    st.write(
        "SolarCast helps you explore solar power generation using weather data, "
        "machine-learning estimates, and historical records."
    )

    st.header("Features")
    forecast_column, history_column = st.columns(2)
    with forecast_column, st.container(border=True):
        st.subheader("Forecasts and predictions")
        st.markdown(
            "- View the current solar generation outlook.\n"
            "- Explore next-day power and energy estimates and download the forecast.\n"
            "- Try your own weather inputs with manual prediction."
        )
    with history_column, st.container(border=True):
        st.subheader("History and records")
        st.markdown(
            "- Compare saved Overview runs in Prediction history.\n"
            "- Find saved manual runs on the Manual prediction page.\n"
            "- Review recorded power history."
        )

    st.header("How it works")
    st.write(
        "SolarCast uses weather data from Open-Meteo. A temperature model estimates "
        "solar-panel temperature, and the power model uses that estimate to predict AC power."
    )
    st.caption("Forecasts are model estimates. See Terms and Conditions for usage details.")
    with st.container(border=True):
        render_model_info()

    st.header("Developers")
    st.markdown(
        "- Federico Leop\n"
        "- Ericka Mae Magdasoc\n"
        "- Jasmine Morgado"
    )
