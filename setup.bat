@echo off
setlocal
title ClaimGuard - one-time setup
cd /d "%~dp0"
echo ==============================================
echo   ClaimGuard one-time setup (run once)
echo ==============================================
where python >nul 2>nul || (echo [ERROR] Python is not installed. Install Python 3.12 or 3.13 and tick "Add python.exe to PATH". & pause & exit /b 1)
python -c "import sys; sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,13) else 1)" || (echo [ERROR] Your Python version is not supported. Install Python 3.12 or 3.13 ^(64-bit^) from python.org and run this file again. & pause & exit /b 1)
where node >nul 2>nul || (echo [ERROR] Node.js is not installed. Install Node.js 20 LTS from nodejs.org. & pause & exit /b 1)
where mysql >nul 2>nul || echo [NOTE] The mysql command is not on PATH. That is fine, but MySQL Server must be installed and running.

echo.
echo [1/7] Python environment...
cd backend
if not exist venv\Scripts\python.exe (python -m venv venv || goto :fail)
echo [2/7] Installing Python packages (5-15 minutes, please wait)...
venv\Scripts\python.exe -m pip install --upgrade pip >nul
venv\Scripts\python.exe -m pip install -r requirements.txt || goto :fail

echo [3/7] Settings file (.env)...
venv\Scripts\python.exe make_env.py || goto :fail

echo [4/7] Creating the database...
venv\Scripts\python.exe create_db.py || goto :fail

echo [5/7] Creating database tables...
for %%f in (schema phase5_1 phase5_3 phase6_1 phase6_1b phase6_2 phase7_chatbot phase8_insights) do (
  venv\Scripts\python.exe run_sql.py ..\database\%%f.sql || goto :fail
)

echo [6/7] Administrator account.
set /p MAKEADMIN=Create an admin / reviewer account now? (Y/N): 
if /i "%MAKEADMIN%"=="Y" venv\Scripts\python.exe create_admin.py

echo [7/7] Web pages (npm install, 3-5 minutes)...
cd ..\frontend
if not exist .env copy .env.example .env >nul
call npm install || goto :fail

echo.
echo ==============================================
echo   Setup finished. Now double-click start.bat
echo ==============================================
pause
exit /b 0

:fail
echo.
echo [ERROR] A step failed. Read the message above, fix it (see User Manual chapter 17.9) and run setup.bat again.
pause
exit /b 1
