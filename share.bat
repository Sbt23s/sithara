@echo off
rem Starts ClaimGuard so that a client can open it from his own computer (browser only).
rem Usage: double-click share.bat   (or:  share.bat 100.x.x.x  to give the address by hand)
cd /d "%~dp0"
title ClaimGuard share launcher
if not exist backend\venv\Scripts\python.exe (echo Run setup.bat first. & pause & exit /b 1)
if not exist frontend\node_modules (echo Run setup.bat first. & pause & exit /b 1)
set "TSIP=%~1"
if "%TSIP%"=="" for /f "delims=" %%I in ('powershell -NoProfile -Command "$t=(Get-Command tailscale -ErrorAction SilentlyContinue).Source; if(-not $t -and (Test-Path 'C:\Program Files\Tailscale\tailscale.exe')){$t='C:\Program Files\Tailscale\tailscale.exe'}; if($t){(& $t ip -4 | Select-Object -First 1)}"') do set "TSIP=%%I"
if "%TSIP%"=="" (
  echo Tailscale was not found or you are not signed in to it.
  echo Install Tailscale, sign in, and run this file again. ^(User Manual chapter 18^)
  pause & exit /b 1
)
echo Using the address %TSIP%
echo.
echo [1/3] Letting only the private Tailscale network reach ports 8000 and 5178...
netsh advfirewall firewall delete rule name="ClaimGuard Tailscale" >nul 2>nul
netsh advfirewall firewall add rule name="ClaimGuard Tailscale" dir=in action=allow protocol=TCP localport=8000,5178 remoteip=100.64.0.0/10,127.0.0.1 >nul 2>nul
if errorlevel 1 echo    ^(Could not set the firewall rule. Right-click share.bat, choose "Run as administrator" once.^)
echo [2/3] Preparing the web pages for this address (10-30 seconds)...
set "VITE_API_URL=http://%TSIP%:8000"
set "FRONTEND_ORIGIN=http://%TSIP%:5178"
pushd frontend
call npm run build >nul || (popd & echo Building the web pages failed. & pause & exit /b 1)
popd
echo [3/3] Starting ClaimGuard...
start "ClaimGuard Backend" cmd /k "set FRONTEND_ORIGIN=http://%TSIP%:5178&& cd /d %~dp0backend && venv\Scripts\python.exe -m uvicorn app.main:app --host %TSIP% --port 8000"
start "ClaimGuard Frontend" cmd /k "cd /d %~dp0frontend && npx vite preview --host %TSIP% --port 5178 --strictPort"
timeout /t 12 /nobreak >nul
echo.
echo ==================================================================
echo   Give this address to your client:   http://%TSIP%:5178
echo   (it opens only for people who joined your Tailscale network)
echo   Keep the two black windows open and keep this laptop awake.
echo   To stop: double-click stop.bat
echo ==================================================================
start "" http://%TSIP%:5178
pause
