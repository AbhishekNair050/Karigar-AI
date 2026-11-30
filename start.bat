@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" goto :missing
if not exist "frontend\dist\index.html" goto :missing
backend\.venv\Scripts\python.exe scripts\start.py %*
exit /b %errorlevel%
:missing
echo Dependencies or frontend build missing. Run setup.bat first.
exit /b 1
