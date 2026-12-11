@echo off
cd /d "%~dp0"
if not exist .venv py -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if not exist .env copy .env.example .env
 echo.
echo Local defaults: username charan, password change-this-before-deploy
 echo Set ADMIN_PASSWORD and SECRET_KEY in your environment before using beyond local testing.
python -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
