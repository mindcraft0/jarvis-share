@echo off
REM Glimmerlings world server (Alex 11/21): the colony lives here 24/7. Phones/iPad view it via the pad (/games/Glimmerlings.html).
REM Safe to run twice: a second copy sees port 8165 in use and exits. Also started by "Start Jarvis Pad.bat" and the Startup folder.
cd /d "%~dp0glimmer"
title Glimmerlings world
"C:\Program Files\nodejs\node.exe" glimmer_server.js
