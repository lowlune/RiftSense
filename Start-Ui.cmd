@echo off
setlocal
title LoL Coach UI
cd /d "%~dp0ui"

if not defined LEAGUEHELPER_PORT set "LEAGUEHELPER_PORT=7777"
set "PORT=%LEAGUEHELPER_PORT%"
set "BASE=http://127.0.0.1:%PORT%"
set "HEALTH=%BASE%/api/health"

call :ready
if not errorlevel 1 goto open

echo Starting LeagueHelper UI server...
start "leaguehelper-ui" /min python server.py

set /a tries=0
:wait
call :ready
if not errorlevel 1 goto open
set /a tries+=1
if %tries% geq 120 goto failed
timeout /t 2 /nobreak >nul
goto wait

:failed
echo.
echo ERROR: LeagueHelper UI did not answer %HEALTH% within ~240 seconds.
echo Check Python and the application logs, or run "python server.py" in the ui folder.
pause
exit /b 1

:open
start "" "%BASE%"
exit /b 0

:ready
set "CODE="
for /f %%C in ('curl.exe -s -o nul -w "%%{http_code}" --max-time 2 "%HEALTH%" 2^>nul') do set "CODE=%%C"
if not "%CODE%"=="200" exit /b 1
exit /b 0
