@echo off
setlocal
title LoL AutoCoach
if not defined LEAGUEHELPER_PORT set "LEAGUEHELPER_PORT=7777"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0AutoCoach.ps1" -TimelineUrl "http://127.0.0.1:%LEAGUEHELPER_PORT%/api/events"
pause
