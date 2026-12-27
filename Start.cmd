@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto ready
where py >nul 2>nul
if not errorlevel 1 (
  py -3.12 -m venv .venv
) else (
  python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" goto needpython
:ready
".venv\Scripts\python.exe" -X utf8 setup_studio.py
if errorlevel 1 goto failed
exit /b 0
:needpython
echo Please install Python 3.12 x64 with the Python launcher from https://www.python.org/downloads/windows/
:failed
echo Startup failed. See README.md for troubleshooting.
pause
exit /b 1
