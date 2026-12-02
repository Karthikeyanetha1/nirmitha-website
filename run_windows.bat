@echo off
REM Starts the website on your own computer. Double-click this file, keep the window open.
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (echo Run setup_windows.bat first. & pause & exit /b 1)
call .venv\Scripts\activate.bat
start "" http://127.0.0.1:8000
python serve.py
pause
