@echo off
REM One-click launcher: creates the virtual environment on first run, then starts the app.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [setup] Creating virtual environment with Python 3.12...
    py -3.12 -m venv .venv || python -m venv .venv
    if errorlevel 1 (
        echo Could not create a virtual environment. Install Python 3.9-3.12 from python.org.
        pause
        exit /b 1
    )
    echo [setup] Installing dependencies, this takes a minute...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Dependency install failed.
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -m goku %*
if errorlevel 1 pause
