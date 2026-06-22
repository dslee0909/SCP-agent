@echo off
setlocal

cd /d "%~dp0"

set "PYTHON_EXE=C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe"

if not exist "%PYTHON_EXE%" (
  echo [eval] Python not found: %PYTHON_EXE%
  exit /b 1
)

echo [eval] Running realtime agent evaluation...
"%PYTHON_EXE%" "%~dp0scripts\evaluate_realtime_agent.py" --server http://localhost:8000 --samples 24 %*

if errorlevel 1 (
  echo.
  echo [eval] Evaluation failed. Make sure the demo server is running.
  exit /b %errorlevel%
)

echo.
echo [eval] Result: data\processed\realtime_agent_eval.json
echo [eval] Share doc: docs\progress_share_2026-06-23.md
endlocal
