@echo off
REM Opens a separate Chrome window for the agent, with its own profile folder.
REM The first time: log in to VinSearch in this window and open the remote desktop.
REM Leave this window open (not minimized) while the agent runs.
REM Only programs on this computer can connect to it (port 9222 on 127.0.0.1).

set "PROFILE=%~dp0.chrome-profile"
set "EPC_URL=https://login.vinsearch.online/portal/webclient/#/desktop"

set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" (
  echo Chrome was not found. Install Google Chrome first.
  exit /b 1
)

start "" "%CHROME%" --remote-debugging-port=9222 --user-data-dir="%PROFILE%" --no-first-run --no-default-browser-check --start-maximized --disable-backgrounding-occluded-windows --disable-renderer-backgrounding --disable-background-timer-throttling --disable-features=CalculateNativeWinOcclusion "%EPC_URL%"
