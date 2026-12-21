@echo off
rem Makes Windows run backup.bat automatically every day at 9 PM (run once).
schtasks /Create /SC DAILY /ST 21:00 /TN "ClaimGuard Backup" /TR "\"%~dp0backup.bat\" auto" /F
if errorlevel 1 (echo Could not create the schedule. & pause & exit /b 1)
echo Daily backup at 9 PM is set. The laptop must be on at that time.
echo To remove it later: schtasks /Delete /TN "ClaimGuard Backup" /F
pause
