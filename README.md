# SolarCast

SolarCast is a Streamlit dashboard that uses local weather data and machine
learning to estimate current solar power output and forecast tomorrow’s hourly
power and total energy production.

## Features

- **Overview and Weather** show the current solar power estimate, local weather,
  and the inputs used for the prediction.
- **Next-day forecast** charts 24 hourly power estimates in kW, summarizes total
  energy in kWh and peak production time, and exports the forecast as a CSV.
- **Manual prediction** accepts a date, time, solar irradiance, and air
  temperature. Enter a panel temperature or let SolarCast estimate it.
- **Prediction history** compares saved Overview results. Saved manual runs
  appear on the Manual prediction page.
- **Power history** charts hourly averages from historical solar plant records.
- **About** reports model performance using R², root mean square error (RMSE),
  and mean absolute error (MAE).

## How it works

1. The browser requests your device location with permission. SolarCast sends
   rounded coordinates to Open-Meteo for weather and BigDataCloud for the place
   name. Location access works on HTTPS and localhost. If a place name is
   unavailable, the dashboard displays the coordinates. If device location is
   unavailable, it uses Cabadbaran City, Philippines. Dashboard times use
   Philippine Time (PHT).
2. A scikit-learn Gradient Boosting Regressor estimates AC power from solar
   irradiance, air temperature, panel temperature, and time features. Overview
   estimates panel temperature with a formula. The next-day forecast and manual
   prediction can use the bundled panel-temperature model.
3. Supabase handles sign-in and stores Overview and manual prediction history
   for each account.

The power model was trained and evaluated on historical generation and weather
records from two solar plants. The next-day forecast is an experimental
estimate for one inverter and needs validation at the forecast location.
See the [model training notebook](notebooks/solarcast_model_training.ipynb).

## Run locally

You’ll need Git, Python 3.12, and a Supabase project. Run the following
commands in PowerShell.

1. Clone the repository and install the pinned dependencies.

   ```powershell
   git clone https://github.com/me3o0w/SolarCast.git
   cd SolarCast
   python -m venv .venv
   .venv/Scripts/python.exe -m pip install -r requirements.txt
   ```

2. Apply the [database migrations](supabase/migrations/) in filename order.
   Copy the secrets template and set `url` and `publishable_key` under
   `[supabase]` to your project’s values.

   ```powershell
   Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```

   Configure sign-up and password recovery redirects using the
   [Supabase setup guide](SUPABASE_SETUP.md). The local secrets file is gitignored.

3. Start Streamlit, open [localhost on port 8501](http://localhost:8501), and
   sign in or create an account.

   ```powershell
   .venv/Scripts/python.exe -m streamlit run app/app.py
   ```

The [dev container configuration](.devcontainer/devcontainer.json) installs the
same dependencies and starts Streamlit in GitHub Codespaces.

## Project structure

| Path | Contents |
| --- | --- |
| [`app/`](app/) | Streamlit dashboard, weather integration, and prediction logic |
| [`data/`](data/) | Historical solar generation and weather sensor data |
| [`models/`](models/) | Bundled AC power and panel-temperature models |
| [`notebooks/`](notebooks/) | Model training and evaluation notebook |
| [`supabase/migrations/`](supabase/migrations/) | Database schema and access policies |
| [`tests/`](tests/) | Unit tests and Streamlit app tests |

## Run tests

From the repository root, use the same virtual environment.

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests
```

## Developers

- Federico Leop
- Ericka Mae Magdasoc
- Jasmine Morgado
