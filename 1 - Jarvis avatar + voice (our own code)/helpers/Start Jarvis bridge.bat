@echo off
title Jarvis bridge (laptop link) - close to stop
cd /d "%~dp0"
rem Listen ONLY on this PC's Tailscale address, so only your own devices can reach it.
set TSIP=
for /f %%i in ('"C:\Program Files\Tailscale\tailscale.exe" ip -4 2^>nul') do set TSIP=%%i
if "%TSIP%"=="" (
  echo Tailscale isn't running or signed in on this PC. Open Tailscale, sign in, then run this again.
  pause
  exit /b 1
)
echo Laptop add-on setting:  "bridge_url": "http://%TSIP%:8110"
echo Password ("bridge_token") is in jarvis_bridge_token.txt next to this file.
python -u jarvis_bridge.py %TSIP% 8110
pause
