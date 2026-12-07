@echo off
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 or newer is required.
  pause
  exit /b 1
)
python start.py %*
if errorlevel 1 (
  echo.
  echo CarePay did not start.
  pause
)
