# SolarCast

SolarCast is a Streamlit app that uses Open-Meteo weather data and machine
learning to estimate solar power for your device location. It shows current
output estimates and forecasts the next day's hourly power and total energy
production.

## Features

- **Overview and Weather** show the current solar generation estimate, local
  weather conditions, and the inputs used for the power prediction.
- SolarCast requests your device location when the dashboard opens. Allow
  browser access to see your city or locality in Overview, Weather, and Next-day
  forecast as your device moves. SolarCast shares rounded coordinates with
  BigDataCloud for the place name and Open-Meteo for weather. If the place name
  is unavailable, SolarCast shows the coordinates. Live location works on HTTPS
  or localhost. When your location is unavailable, SolarCast displays
  **Can’t find your location** and shows weather for Cabadbaran City,
  Philippines. Times are shown in Philippine Time (PHT).
- **Next-day forecast** charts hourly power in kW, summarizes daily energy in
  kWh and the peak production hour, and exports the forecast as a CSV file.
- **Manual prediction** lets you enter a date, time, solar irradiance, and air
  temperature. You can supply a panel temperature or let SolarCast estimate it.
- **Prediction history** compares Overview predictions saved to your account.
  Saved manual runs appear under **Manual prediction**. **Power history** charts
  hourly averages from recorded plant data included in the repository.
- **Model performance** shows the power model's R², RMSE, and MAE on its test set.

## How it works

SolarCast feeds solar irradiance, air temperature, panel temperature, and time
features into a scikit-learn Gradient Boosting Regressor to estimate AC power.
The training notebook uses historical generation and weather records from two
solar plants. Next-day forecasts and manual predictions can use the bundled
panel-temperature model. The Overview uses a formula based on air temperature
and solar irradiance.

The next-day forecast is an experimental estimate for one inverter. The model's
test metrics come from historical plant data, and the forecast still requires
local validation in Cabadbaran City.

## Run locally

You need Python 3.12 and a Supabase project. The dashboard requires sign-in, and
Supabase stores each account's prediction history.

1. From the repository root, create a virtual environment and install the pinned
   dependencies. These commands use PowerShell.

   ```powershell
   python -m venv .venv
   .venv/Scripts/python.exe -m pip install -r .devcontainer/requirements.txt
   ```

2. Apply the [database migrations](supabase/migrations/) in filename order. Copy
   the secrets template and set `url` and `publishable_key` under `[supabase]`
   to your project's values.

   ```powershell
   Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```

   Follow the [Supabase setup guide](SUPABASE_SETUP.md) to configure sign-up and
   password-recovery redirects. Keep `.streamlit/secrets.toml` out of Git.

3. Start Streamlit, open [localhost on port 8501](http://localhost:8501), and
   sign in or create an account.

   ```powershell
   .venv/Scripts/python.exe -m streamlit run app/app.py
   ```

The [dev container configuration](.devcontainer/devcontainer.json) also installs
the dependencies and starts the app in GitHub Codespaces.

## Project files

| Path | Contents |
| --- | --- |
| [`app/`](app/) | Streamlit dashboard, weather integration, and prediction logic |
| [`data/`](data/) | Historical solar generation and weather sensor data |
| [`models/`](models/) | Bundled AC power and panel-temperature models |
| [`notebooks/solarcast_model_training.ipynb`](notebooks/solarcast_model_training.ipynb) | Data preparation, model training, and evaluation |
| [`supabase/migrations/`](supabase/migrations/) | Database schema and access policies |
| [`tests/`](tests/) | Unit tests and Streamlit app tests |

## Tests

From the repository root, run the test suite with the same virtual environment.

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests
```
