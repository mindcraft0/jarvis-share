@echo off
title Wake word test - say "Alexa"
"%~dp0.venv\Scripts\python.exe" "%~dp0listen.py" alexa
pause
