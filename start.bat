@echo off
cd /d "%~dp0"

echo [1/3] Installing dependencies...
python -m pip install -r web\requirements.txt
if errorlevel 1 goto :err

echo [2/3] Opening browser (http://127.0.0.1:8000)...
start "" http://127.0.0.1:8000

echo [3/3] Starting server. Press Ctrl+C to stop.
python -m uvicorn web.app:app --host 127.0.0.1 --port 8000
goto :eof

:err
echo.
echo Failed to install dependencies. Check that Python 3.10+ is installed and added to PATH.
pause
