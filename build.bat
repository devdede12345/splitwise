@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_CMD="
where py >nul 2>nul && set "PYTHON_CMD=py"
if "%PYTHON_CMD%"=="" where python >nul 2>nul && set "PYTHON_CMD=python"

if "%PYTHON_CMD%"=="" (
  echo [ERROR] Python was not found.
  echo Please install Python 3.10+ from https://www.python.org/downloads/windows/
  echo During installation, enable "Add python.exe to PATH".
  pause
  exit /b 1
)

echo === Creating venv ===
if not exist .venv (
  %PYTHON_CMD% -m venv .venv
)
call .venv\Scripts\activate.bat

echo === Installing dependencies ===
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo === Building EXE with PyInstaller ===
python -m PyInstaller panel.spec --noconfirm --clean

if exist "dist\WinPanel.exe" (
  echo.
  echo ============================================
  echo   BUILD SUCCESS
  echo   Output: dist\WinPanel.exe
  echo ============================================
  echo.
) else (
  echo.
  echo [ERROR] Build failed. Check errors above.
)

pause
