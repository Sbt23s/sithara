@echo off
title ClaimGuard Public Link
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0public.ps1"
echo.
pause
