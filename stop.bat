@echo off
echo Stopping ClaimGuard...
rem 1) close the two windows opened by start.bat
taskkill /FI "WINDOWTITLE eq ClaimGuard Backend*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq ClaimGuard Frontend*" /T /F >nul 2>nul
rem 2) make sure nothing is left listening on the ClaimGuard ports (8000 = backend, 5178 = web pages)
for %%P in (8000 5178) do (
  for /f "tokens=5" %%I in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do taskkill /PID %%I /T /F >nul 2>nul
)
taskkill /FI "WINDOWTITLE eq ClaimGuard Tunnel*" /T /F >nul 2>nul
taskkill /IM cloudflared.exe /F >nul 2>nul
echo Done. ClaimGuard is stopped.
timeout /t 3 >nul
