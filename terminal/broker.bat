@echo off
REM Moomoo broker terminal launcher (Windows).
REM   broker.bat         -> SIMULATE (safe default)
REM   broker.bat real    -> REAL account (live money)
REM   broker.bat sim     -> SIMULATE
REM
REM Arm the live account only when you explicitly pass "real". Double-clicking
REM this file must never reach the real account.
setlocal EnableExtensions
cd /d "%~dp0"

set "MODE=sim"
if /i "%~1"=="real"   set "MODE=real"
if /i "%~1"=="--real" set "MODE=real"
if /i "%~1"=="sim"    set "MODE=sim"
if /i "%~1"=="--sim"  set "MODE=sim"
if /i not "%~1"=="" if /i not "%~1"=="real" if /i not "%~1"=="--real" if /i not "%~1"=="sim" if /i not "%~1"=="--sim" (
  echo Usage: broker.bat [sim^|real]
  pause
  exit /b 2
)

REM --- locate a Python that can import moomoo -------------------------------
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY if exist "%USERPROFILE%\.hermes\mcp-servers\moomoo\.venv\Scripts\python.exe" set "PY=%USERPROFILE%\.hermes\mcp-servers\moomoo\.venv\Scripts\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\moomoo\.venv\Scripts\python.exe" set "PY=%LOCALAPPDATA%\moomoo\.venv\Scripts\python.exe"
if not defined PY (
  for /f "delims=" %%P in ('where python 2^>nul') do if not defined PY set "PY=%%P"
)
if not defined PY (
  echo ERROR: no Python found.
  echo   Create the venv for this folder and install the SDK:
  echo     python -m venv .venv
  echo     .venv\Scripts\pip install moomoo-api
  pause
  exit /b 1
)

"%PY%" -c "import moomoo" >nul 2>&1
if errorlevel 1 (
  echo ERROR: the moomoo SDK is not installed for this Python:
  echo   %PY%
  echo   Install it with: "%PY%" -m pip install moomoo-api
  pause
  exit /b 1
)

REM --- OpenD must be listening or every command hangs ----------------------
"%PY%" -c "import socket,sys; s=socket.socket(); s.settimeout(1.5); sys.exit(0 if s.connect_ex(('127.0.0.1',11111))==0 else 1)" >nul 2>&1
if errorlevel 1 (
  echo ERROR: OpenD is not reachable on 127.0.0.1:11111.
  echo   Start moomoo_OpenD and wait for it to show "ready", then retry.
  pause
  exit /b 1
)

if /i "%MODE%"=="real" (
  echo ==========================================================
  echo   REAL ACCOUNT - orders will hit live money.
  echo   Unlock trading in the OpenD window before placing orders.
  echo ==========================================================
  "%PY%" broker.py --real
) else (
  echo Starting SIMULATE broker (paper). Use "broker.bat real" for live.
  "%PY%" broker.py
)

echo.
echo Terminal closed.
pause
endlocal
