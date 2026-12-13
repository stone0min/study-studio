@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if exist ".venv\Scripts\python.exe" goto deps
py -3 -m venv .venv || python -m venv .venv || goto fail
:deps
".venv\Scripts\python.exe" -c "import pypdf" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
if not defined STUDY_PORT set "STUDY_PORT=8877"
echo Open http://127.0.0.1:%STUDY_PORT% in your browser.
".venv\Scripts\python.exe" server.py
if not errorlevel 1 exit /b 0
:fail
echo Check Python 3.10+ and the installation instructions in README.md.
pause
exit /b 1
