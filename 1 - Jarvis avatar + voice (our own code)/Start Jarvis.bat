@echo off
rem THE live Jarvis (our own code). Server on 8100 + avatar page on 5173 = the addresses everything else expects,
rem so the Jarvis Pad, iPad (Tailscale), alarms, Anki add-on, Discord and Claude's listener all find her.
rem Test copy on 8200/5273: "Start Jarvis Avatar (new).bat".
title Start Jarvis
cd /d "%~dp0"
set PYTHONUTF8=1
set "JARVIS_INBOX=%~dp0helpers\claude_inbox.jsonl"
set "JARVIS_HEARTBEAT=%~dp0helpers\claude_heartbeat"
set "JARVIS_LEGACY_AUDIO=%~dp0server\audio"
set "JARVIS_BREAK_FILE=%~dp0helpers\break_state.json"
netstat -ano | findstr /r /c:"127.0.0.1:8100 .*LISTENING" /c:"0.0.0.0:8100 .*LISTENING" >nul || start "Jarvis server (8100)" /D "%~dp0server" /min cmd /k ".venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8100"
netstat -ano | findstr /r /c:"127.0.0.1:5173 .*LISTENING" >nul || start "Jarvis page (5173)" /D "%~dp0client" /min cmd /k "node_modules\.bin\vite --host 127.0.0.1 --port 5173 --strictPort"
timeout /t 6 /nobreak >nul
if not "%1"=="nobrowser" start "" http://127.0.0.1:5173
