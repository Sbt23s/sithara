@echo off
cd /d "%~dp0"
title ClaimGuard launcher
if not exist backend\venv\Scripts\python.exe (echo Run setup.bat first. & pause & exit /b 1)
if not exist backend\.env (echo Run setup.bat first. & pause & exit /b 1)
echo Starting ClaimGuard... (MySQL service must be running)
start "ClaimGuard Backend" cmd /k "cd /d %~dp0backend && venv\Scripts\python.exe -m uvicorn app.main:app --port 8000"
start "ClaimGuard Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
echo Waiting for the servers...
timeout /t 12 /nobreak >nul
start "" http://localhost:5178
echo.
echo ClaimGuard is open in your browser:  http://localhost:5178
echo To stop everything, double-click stop.bat
timeout /t 5 >nul
