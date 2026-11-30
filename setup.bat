@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1 || (echo Python 3.11 or newer is required on PATH. & exit /b 1)
where node >nul 2>&1 || (echo Node.js 22 or newer is required on PATH. & exit /b 1)
where npm.cmd >nul 2>&1 || (echo npm is required on PATH. & exit /b 1)
python -c "import sys; sys.exit(sys.version_info < (3,11))" || goto :fail
if not exist "backend\.venv\Scripts\python.exe" python -m venv backend\.venv
if errorlevel 1 goto :fail
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-local.txt || goto :fail
echo Preparing the local multilingual Whisper base model...
backend\.venv\Scripts\python.exe backend\app\speech.py || goto :fail
pushd frontend
call npm.cmd ci --no-audit --no-fund
if errorlevel 1 (popd & goto :fail)
call npm.cmd run build
if errorlevel 1 (popd & goto :fail)
popd
echo Setup complete. Run start.bat to open KarigarAI.
exit /b 0
:fail
echo Setup failed. Check the error above. Use Python 3.11+ and Node.js 22+.
exit /b 1
