@echo off
setlocal

cd /d "%~dp0"

echo [demo] Starting SCP Agent demo...
echo [demo] Dashboard will be available at http://localhost:8000

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_demo.ps1" -ForceRestart -Scenario rf_drift -TargetChamber CH-01 -AllowPartialWaferMap

if errorlevel 1 (
  echo.
  echo [demo] Failed to start. Check logs\demo\api_server.err.log
  exit /b %errorlevel%
)

echo.
echo [demo] Ready. Open http://localhost:8000
endlocal
