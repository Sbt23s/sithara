@echo off
cd /d "%~dp0backend"
if not exist venv\Scripts\python.exe (echo Run setup.bat first. & pause & exit /b 1)
echo Making a backup of the database and the uploaded bills...
venv\Scripts\python.exe backup.py %*
if errorlevel 1 (echo. & echo Backup FAILED. Read the message above. & pause & exit /b 1)
echo Done. The backup is in the folder "backups" next to the backend folder.
echo Tip: copy that ZIP to a pen-drive or another drive now and then.
if "%1"=="" timeout /t 5 >nul
