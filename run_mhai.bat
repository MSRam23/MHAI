@echo off
REM ---------------------------
REM Activate Python virtual environment
REM ---------------------------
call venv\Scripts\activate

REM ---------------------------
REM Set Flask environment variables
REM ---------------------------
set FLASK_APP=app.py
set FLASK_ENV=development

REM ---------------------------
REM Start Flask in a new command window
REM ---------------------------
start cmd /k "flask run"

REM ---------------------------
REM Open default browser to the app
REM ---------------------------
timeout /t 5 >nul
start http://127.0.0.1:5000

REM ---------------------------
REM Done
REM ---------------------------
echo Flask is starting... Browser should open shortly.
pause
