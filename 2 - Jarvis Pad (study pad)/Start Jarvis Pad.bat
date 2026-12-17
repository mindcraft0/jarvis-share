@echo off
cd /d "%~dp0"
title Jarvis Pad server
REM Glimmerlings world server (minimized; exits by itself if already running)
start "Glimmerlings world" /min "%~dp0Start Glimmerlings.bat"
python pad_server.py
pause
