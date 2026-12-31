@echo off
setlocal
title LeagueHelper
cd /d "%~dp0"

if exist "%~dp0LeagueHelper.exe" (
  start "" "%~dp0LeagueHelper.exe" %*
  exit /b 0
)

echo %* | findstr /i /c:"--console" >nul
if not errorlevel 1 (
  where py.exe >nul 2>nul
  if not errorlevel 1 (
    start "" py.exe -3 "%~dp0tools\desktop_app.py" %*
    exit /b 0
  )
  where python.exe >nul 2>nul
  if not errorlevel 1 (
    start "" python.exe "%~dp0tools\desktop_app.py" %*
    exit /b 0
  )
)

where pyw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pyw.exe -3 "%~dp0tools\desktop_app.py" %*
  exit /b 0
)

where pythonw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pythonw.exe "%~dp0tools\desktop_app.py" %*
  exit /b 0
)

echo LeagueHelper desktop launcher needs the packaged LeagueHelper.exe or Python 3 with pystray, Pillow and pywebview installed.
echo For developer fallback, run Start-Ui.cmd and Start-AutoCoach.cmd.
pause
exit /b 1
