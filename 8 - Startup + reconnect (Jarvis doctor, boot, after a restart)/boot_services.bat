@echo off
rem Starts Alex's Jarvis services at login (Startup shortcut "Jarvis boot services", set up 2026-11-24 for the nightly restart).
rem Already in Startup separately: Discord bridge, Glimmerlings, clap lights, Piper TTS, SearXNG, Ollama, Anki remote.
rem Each piece is skipped if ITS OWN listener is up (11/24 fix: Tailscale serve also listens on 8100/5173 on the tailnet IP, so match 127.0.0.1 only), so running this twice is harmless.
title Jarvis boot services
cd /d "%~dp0"
echo %date% %time%  boot_services.bat started>> nightly.log
timeout /t 20 /nobreak >nul

rem --- Jarvis Pad (:8130) - also starts Glimmerlings if needed
netstat -ano | findstr /r /c:"127.0.0.1:8130 .*LISTENING" /c:"0.0.0.0:8130 .*LISTENING" >nul || start "Jarvis Pad server" /min "D:\Projects\study-pad\Start Jarvis Pad.bat"

rem --- Jarvis voice + avatar (folder 1 = D:\Projects\jarvis-avatar)
start "Start Jarvis" /min "D:\Projects\jarvis-avatar\Start Jarvis.bat" nobrowser

rem --- Jarvis laptop bridge (:8110) needs Tailscale up first: wait up to ~5 min
set /a tries=0
:waitts
"C:\Program Files\Tailscale\tailscale.exe" ip -4 >nul 2>&1 && goto tsup
set /a tries+=1
if %tries% geq 30 goto tsfail
timeout /t 10 /nobreak >nul
goto waitts
:tsup
netstat -ano | findstr /r /c:"100\.[0-9.]*:8110 .*LISTENING" >nul || start "Jarvis bridge" /min "D:\Projects\jarvis-avatar\helpers\Start Jarvis bridge.bat"
echo %date% %time%  boot services launched (tailscale ok)>> nightly.log
exit /b 0
:tsfail
echo %date% %time%  boot services launched, but Tailscale never came up - Jarvis bridge NOT started>> nightly.log
exit /b 0

