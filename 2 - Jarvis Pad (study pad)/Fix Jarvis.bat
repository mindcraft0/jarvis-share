@echo off
title Fix Jarvis
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0jarvis_doctor.ps1" %*
pause
