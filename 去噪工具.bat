@echo off
rem Opens the local web app through uv. uv creates .venv and installs the locked dependencies on the first run.
rem Keep this file ASCII: cmd misreads UTF-8 batch files.
setlocal
cd /d "%~dp0"
where uv >nul 2>nul
if errorlevel 1 (
  echo uv was not found on PATH.
  echo Install uv from https://docs.astral.sh/uv/ and double-click this file again.
  pause
  exit /b 1
)
uv sync --frozen --no-dev --quiet
if errorlevel 1 (
  echo.
  echo Dependency sync failed, see the messages above.
  pause
  exit /b 1
)
set "PYW=%~dp0.venv\Scripts\pythonw.exe"
if not exist "%PYW%" set "PYW=%~dp0.venv\Scripts\python.exe"
start "" "%PYW%" -m gpt_anime_denoise.web --launch
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Setup did not finish, see the messages above.
pause
exit /b 1
