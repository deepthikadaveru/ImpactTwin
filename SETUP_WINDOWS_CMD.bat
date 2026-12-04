@echo off
setlocal
cd /d "%~dp0"
echo === ImpactTwin Windows setup (Command Prompt) ===
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher 'py' was not found. Install Python 3.11 or 3.12 and enable Add Python to PATH.
  pause
  exit /b 1
)
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 was not found. Trying Python 3.11...
  py -3.11 --version >nul 2>nul
  if errorlevel 1 (
    echo Install Python 3.11 or 3.12, then rerun this file.
    pause
    exit /b 1
  )
  py -3.11 -m venv .venv
) else (
  py -3.12 -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[gnn,dev]"
if errorlevel 1 (
  echo Dependency installation failed. Check internet access and the error above.
  pause
  exit /b 1
)
set PYTHONPATH=backend
python -m pytest -q
if errorlevel 1 (
  echo Tests failed. Read the error above before using the project.
  pause
  exit /b 1
)
echo Setup and backend tests completed.
echo Next: read docs\GNN_TRAINING.md for GNNet conversion instructions.
pause
