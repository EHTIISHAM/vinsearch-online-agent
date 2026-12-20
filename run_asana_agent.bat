@echo off
rem Runs the VIN agent on its own: takes the cards in the Asana "Pendientes" column, looks the parts
rem up in VinSearch, writes the codes on each card and moves it. Looks for new cards every 5 minutes.
rem Before: start_chrome.bat, log in to VinSearch, leave that window open. Ctrl+C here to stop.
cd /d "%~dp0"
".venv\Scripts\python.exe" run_demo.py --asana --watch 5
pause
