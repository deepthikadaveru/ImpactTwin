@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\activate.bat (
  echo Run SETUP_WINDOWS_CMD.bat first.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set PYTHONPATH=backend
python -m uvicorn impacttwin.main:app --host 127.0.0.1 --port 8000 --app-dir backend
