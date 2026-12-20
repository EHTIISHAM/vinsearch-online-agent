@echo off
rem Builds dist\VIN-AI.exe: the desktop app as one program file for the client (no Python needed
rem on their computer, only Google Chrome). Run it again after changing the code or the knowledge.
rem Needs PyInstaller in the project's .venv:  .venv\Scripts\python.exe -m pip install pyinstaller
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name VIN-AI ^
  --icon "%~dp0vin_agent\assets\app.ico" ^
  --add-data "%~dp0vin_agent\knowledge;vin_agent\knowledge" ^
  --add-data "%~dp0vin_agent\assets;vin_agent\assets" ^
  --exclude-module pytest ^
  --workpath build --distpath dist --specpath build ^
  app.py
if errorlevel 1 (
  echo Build failed.
  exit /b 1
)
copy /y "%~dp0packaging\QUICK START.txt" "%~dp0dist\QUICK START.txt" >nul
echo.
echo Done: %~dp0dist\VIN-AI.exe  (give the client this file and dist\QUICK START.txt)
