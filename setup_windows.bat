@echo off
REM One-time setup on Windows. Double-click this file.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is not installed. Install Python 3.11 or newer from python.org, tick "Add Python to PATH", then run this again. & pause & exit /b 1)
python -m venv .venv || (echo Could not create the virtual environment. & pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt || (echo Install failed. Check your internet connection. & pause & exit /b 1)
if not exist .env copy .env.example .env >nul
echo.
echo Setup finished. Now double-click run_windows.bat
pause
