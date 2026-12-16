@echo off
cd /d "%~dp0"
python -c "import urllib.request; assert b'Mochi' in urllib.request.urlopen('http://127.0.0.1:8765/', timeout=1).read()" 2>nul
if not errorlevel 1 (
  start "" http://127.0.0.1:8765/
  exit /b
)
python mochi.py
if errorlevel 1 pause
