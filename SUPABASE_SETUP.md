# SolarCast database

Sign in with a Supabase account to open the SolarCast dashboard.
**Prediction history** shows saved Overview predictions. **Manual prediction**
shows saved manual runs beneath the form. Supabase stores both histories for
your account. Sign in to the same account on another device or browser to see
your saved predictions.
Next-day forecasts are available on screen and as CSV downloads.

Use **My Profile → Delete account** to permanently delete your account and its
saved prediction and forecast history. Confirm the deletion with your current
password. SolarCast returns you to sign-in when the deletion succeeds.

Refreshing a tab keeps you signed in while it can reach the same running
SolarCast server and the session is valid. The tab stores a random identifier,
and the server holds the Supabase tokens. Sign out to clear the session.
SolarCast asks you to sign in again after a server restart or 24 hours without
session activity. Multi-replica deployments need session affinity for refreshes.

## Connect a project

The SolarCast project has been created in Singapore under `me3o0w's Org`,
and its migrations have been applied.

- [Project dashboard](https://supabase.com/dashboard/project/ypwcuspzylvrefurponv)
- [API Keys settings](https://supabase.com/dashboard/project/ypwcuspzylvrefurponv/settings/api-keys)
- Project URL: `https://ypwcuspzylvrefurponv.supabase.co`

1. Create a Supabase project at https://supabase.com/dashboard, or connect the
   Supabase integration in Codex so the project and schema can be provisioned there.
2. Apply the SQL files in `supabase/migrations/` in filename order in the project's SQL editor.
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`. Set
   `url` and `publishable_key` to enable sign-in and account prediction history.
   Set `secret_key` in the server's secrets file or `SUPABASE_SECRET_KEY` in the
   server environment to enable account deletion and shared archive maintenance.
4. Set `auth_redirect_url` to the app's public HTTPS URL when deploying. For local
   development the default is `http://localhost:8501`. In Supabase Auth URL
   Configuration, set the Site URL to the deployed app URL. If testing on a
   different origin, allow the app URL and both callback patterns for that
   origin, for example `http://localhost:8501/\?solar_signup=*` and
   `http://localhost:8501/\?solar_recovery=*`. Keep `{{ .ConfirmationURL }}` in
   the Supabase signup email template so confirmed users return to the welcome
   screen. Use a stable `STREAMLIT_SERVER_COOKIE_SECRET` across app restarts and
   replicas so outstanding confirmation and reset links can still be opened.
   [Supabase redirect URL settings](https://supabase.com/docs/guides/auth/redirect-urls)
   and [email templates](https://supabase.com/docs/guides/auth/auth-email-templates).

## Run locally

With Python 3.12 and the Supabase settings above, run these commands from the
repository root in PowerShell. The dev container installs the same dependencies
automatically.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r .devcontainer/requirements.txt
.venv/Scripts/python.exe -m streamlit run app/app.py
```

Run the tests with `.venv/Scripts/python.exe -m unittest discover -s tests`.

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

`public.solarcast_account_predictions` holds dashboard results. Supabase assigns
each prediction to the signed-in account and limits reads and inserts to that
account. SolarCast saves a new prediction each time you open Overview. If
weather is unavailable, it saves when a fresh reading arrives. If you leave
Overview open, it also saves the first result from fresh weather in each later
hour. Manual prediction saves on submission. Times are displayed in Asia/Manila.

Earlier browser-scoped records are stored separately in
`public.solarcast_guest_predictions`, which records a browser key and has no
account owner. The shared Supabase and local SQLite archives contain previously
saved forecasts.

References: [Supabase API keys](https://supabase.com/docs/guides/getting-started/api-keys),
[Data REST API](https://supabase.com/docs/guides/api),
[PostgREST upsert](https://docs.postgrest.org/en/stable/references/api/tables_views.html#upsert).
