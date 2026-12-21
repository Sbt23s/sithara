@echo off
echo Stopping ClaimGuard...
taskkill /FI "WINDOWTITLE eq ClaimGuard Backend*" /T /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq ClaimGuard Frontend*" /T /F >nul 2>nul
echo Done.
timeout /t 2 >nul
