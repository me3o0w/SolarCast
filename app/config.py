import os
from datetime import timedelta, timezone

# =========================================================
# AUTOMATIC DASHBOARD REFRESH
# =========================================================

REFRESH_INTERVAL = 60  # seconds

# =========================================================
# PATHS
# =========================================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Main AC Power model
MODEL_PATH = os.path.join(
    BASE_DIR,
    "models",
    "solarcast_gradient_boosting.pkl"
)

# Module Temperature model
MODULE_MODEL_PATH = os.path.join(
    BASE_DIR,
    "models",
    "solarcast_module_temperature.pkl"
)

# Historical data
PLANT1_PATH = os.path.join(
    BASE_DIR,
    "data",
    "Plant_1_Generation_Data.csv"
)

# =========================================================
# LIVE WEATHER API
# =========================================================

WEATHER_LOCATION_NAME = "Cabadbaran City"
LOCAL_TIME = timezone(timedelta(hours=8))
# Open-Meteo geocoding point for Cabadbaran, Agusan del Norte.
LATITUDE = 9.12261
LONGITUDE = 125.53549
FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"
