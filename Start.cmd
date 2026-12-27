@echo off
cd /d "%~dp0"
py -c "import flask, requests, waitress" 2>nul || py -m pip install -r requirements.txt
if errorlevel 1 goto fail
py desktop.py
if not errorlevel 1 exit /b
:fail
pause
