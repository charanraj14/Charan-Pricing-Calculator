# Charan Pricing Calculator

A private, single-owner web calculator using the supplied Python pricing engine. The pricing engine source under `core/pricing_engine/` and `core/pricing_service.py` is copied unchanged from your uploaded `core.zip`. The initial material/operation rules are copied from your uploaded `pricing_config.json` (29 materials and 3 operations).

## Features

- Free-text pricing calculation using the existing Python engine (no browser-side pricing rewrite).
- Private sign-in with a signed, HTTP-only session cookie.
- Add, edit, delete, enable/disable materials and operations; aliases and rates are saved to the runtime config.
- Calculation history stored in SQLite.
- Mobile-friendly frontend.
- Railway deployment configuration and persistent data directory support.

## Run locally on Windows

1. Install Python 3.10 or newer.
2. Open this folder and double-click `run_windows.bat`.
3. Open http://127.0.0.1:8000.
4. Default local username: `charan`; default local password: `change-this-before-deploy`. Change this before using the app beyond local testing.

You can also run manually:

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
$env:ADMIN_USERNAME="charan"
$env:ADMIN_PASSWORD="your-long-unique-password"
$env:SECRET_KEY="a-long-random-secret-value"
$env:APP_DATA_DIR="./data"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Deploy privately on Railway

### 1. Upload to GitHub

Create a new **private** GitHub repository named `charan-pricing-calculator`. Upload the contents of this folder (not the outer ZIP file). Do not commit `.env`, passwords, database files, or runtime `data/`.

### 2. Create the Railway service

In Railway, create a project and deploy from the private GitHub repository. Railway detects Python from `requirements.txt` and uses `railway.toml` to start the app.

### 3. Add a persistent volume

In the Railway service, add a Volume and set its mount path to `/data`. Add this variable in the service Variables tab:

```text
APP_DATA_DIR=/data
```

Both the mutable `pricing_config.json` and `pricing_history.db` are written under this directory. The initial config is copied there automatically on first startup. This is essential: without the volume, changes and history may be lost on redeploy.

### 4. Set private login credentials

Add these Railway variables (use your own strong values):

```text
ADMIN_USERNAME=charan
ADMIN_PASSWORD=PASTE_A_LONG_UNIQUE_PASSWORD_HERE
SECRET_KEY=PASTE_A_LONG_RANDOM_SECRET_HERE
COOKIE_SECURE=true
ENVIRONMENT=production
APP_DATA_DIR=/data
```

Generate a random secret key locally with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Never put these values in GitHub or in this README. The app refuses to start in production if the example password or example secret key is still in use.

### 5. Keep the repository private and the app password-protected

Use a private GitHub repository. Railway's generated domain is reachable on the internet, but the calculator, settings, and history APIs require your login. Keep your password and secret key private. The health-check endpoint is intentionally public and exposes only a basic status.

## Persistent data and backups

Runtime data lives in `APP_DATA_DIR`:

- `pricing_config.json` — your current materials and operations, including edits made in the website.
- `pricing_history.db` — calculation history.
- `logs/application.log` — application log.

Back up the Railway volume periodically. Do not delete or replace `pricing_config.json` if you want to retain changes made in the website.

## Important notes

- This is designed for one owner and one Railway app instance. SQLite is appropriate for this low-traffic, single-instance setup. Do not scale this service to multiple replicas while using the SQLite database.
- Keep the Railway volume mounted at `/data` and keep `APP_DATA_DIR=/data`.
- The initial pricing rules are your uploaded configuration; future website edits are stored in the persistent volume.
- The project is branded **Charan Pricing Calculator** throughout.
