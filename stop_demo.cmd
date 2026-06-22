@echo off
setlocal

cd /d "%~dp0"

echo [demo] Stopping SCP Agent demo...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop_demo.ps1" %*

if errorlevel 1 (
  echo.
  echo [demo] Stop command returned an error.
  exit /b %errorlevel%
)

endlocal
