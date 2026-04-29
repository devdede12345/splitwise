@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_CMD="
where py >nul 2>nul && set "PYTHON_CMD=py"
if "%PYTHON_CMD%"=="" where python >nul 2>nul && set "PYTHON_CMD=python"

if "%PYTHON_CMD%"=="" (
  echo Python was not found.
  echo Please install Python 3.10+ from https://www.python.org/downloads/windows/
  echo During installation, enable "Add python.exe to PATH".
  pause
  exit /b 1
)

if not exist .venv (
  %PYTHON_CMD% -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
start http://127.0.0.1:8765
python app.py
