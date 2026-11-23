# SolarCast database

SolarCast opens directly to the dashboard. **Prediction history** compares live
Overview and manual predictions saved in Supabase for the current browser.
History is available after a refresh while the browser retains the site's data.
Next-day forecasts are available on screen and as CSV downloads.

## Connect a project

The SolarCast project has been created in Singapore under `me3o0w's Org`,
and its migrations have been applied.

- [Project dashboard](https://supabase.com/dashboard/project/ypwcuspzylvrefurponv)
- [API Keys settings](https://supabase.com/dashboard/project/ypwcuspzylvrefurponv/settings/api-keys)
- Project URL: `https://ypwcuspzylvrefurponv.supabase.co`

1. Create a Supabase project at https://supabase.com/dashboard, or connect the
   Supabase integration in Codex so the project and schema can be provisioned there.
2. Apply the SQL files in `supabase/migrations/` in filename order in the project's SQL editor.
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and
   configure the project URL and server key for guest predictions and archive maintenance.
   SolarCast can keep predictions for the current session if storage is unavailable
   in the browser or the database connection has yet to be configured.

## Shared archive maintenance

The archive commands use the project's server secret key or legacy `service_role`
key. Set `secret_key` in the gitignored `.streamlit/secrets.toml` file or set
`SUPABASE_SECRET_KEY` in the server environment.

```powershell
.venv/Scripts/python.exe scripts/supabase_database.py check
.venv/Scripts/python.exe scripts/supabase_database.py migrate-local
```

`migrate-local` copies SQLite snapshots into the shared archive, skips duplicate
snapshots on reruns, and preserves the original SQLite records.

## Data and access

`public.solarcast_guest_predictions` holds new dashboard results. The application
server reads and inserts rows using a key derived from a randomly generated token
in the visitor's browser. Overview saves the first result from fresh weather each
hour per browser, and Manual prediction saves on submission. Times are displayed
in Asia/Manila.

Previously saved account predictions and next-day forecasts remain in their
existing Supabase tables. The local SQLite archive contains saved forecasts.

References: [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys),
[Data REST API](https://supabase.com/docs/guides/api),
[PostgREST upsert](https://docs.postgrest.org/en/stable/references/api/tables_views.html#upsert).
