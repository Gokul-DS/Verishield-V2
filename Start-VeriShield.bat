@echo off
setlocal
cd /d "%~dp0"
set "DEMO_MODE=false"
set "VERISHIELD_OPEN_BROWSER=1"
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -m venv .venv
if not errorlevel 1 goto deps
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))"
if errorlevel 1 goto needpython
python -m venv .venv
if errorlevel 1 goto needpython
:deps
set "PY=.venv\Scripts\python.exe"
if not exist ".venv\installed.txt" goto install
fc /b requirements.txt .venv\installed.txt >nul
if not errorlevel 1 goto run
:install
echo Installing the local OCR model and Python packages. The first run needs internet.
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
"%PY%" -m pip check
if errorlevel 1 goto failed
copy /y requirements.txt .venv\installed.txt >nul
:run
echo Open or create a private profile. Password input is hidden.
"%PY%" desktop.py
if errorlevel 1 goto failed
exit /b 0
:needpython
echo Install 64-bit Python 3.12 with the Windows launcher and try again.
:failed
echo See the message above. Keep the entire extracted folder together.
pause
exit /b 1
