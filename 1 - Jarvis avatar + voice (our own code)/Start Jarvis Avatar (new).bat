@echo off
rem New Jarvis avatar (own code): server on 8200 + page on 5273. Does NOT touch the old Jarvis (8100/5173).
start "Jarvis Avatar server (8200)" /min cmd /k ""%~dp0server\.venv\Scripts\python.exe" -m uvicorn app:app --app-dir "%~dp0server" --host 127.0.0.1 --port 8200"
start "Jarvis Avatar page (5273)" /min cmd /k "cd /d "%~dp0client" && npm run dev"
timeout /t 4 >nul
start "" http://127.0.0.1:5273
