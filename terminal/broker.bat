@echo off
cd /d "%~dp0"
if /i "%1"=="sim" (
  echo Starting SIM broker...
  .venv\Scripts\python.exe broker.py
) else (
  echo Starting REAL broker...
  .venv\Scripts\python.exe broker.py --real
)
pause
