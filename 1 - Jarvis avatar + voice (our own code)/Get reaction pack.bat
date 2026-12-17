@echo off
rem Downloads Alex's private Jarvis REACTION PACK (animations + sounds the reactions play) into client\public.
rem Separate private repo on purpose (the files aren't licensed for sharing): https://github.com/mindcraft0/jarvis-reaction-pack
rem You need an invite. Without it: Jarvis still runs (Kenney sounds), and SOURCES.md in the pack says where to download each file yourself.
title Get Jarvis reaction pack
cd /d "%~dp0"
set "PACK=%TEMP%\jarvis-reaction-pack"
if exist "%PACK%\.git" ( git -C "%PACK%" pull --quiet ) else ( git clone --quiet https://github.com/mindcraft0/jarvis-reaction-pack.git "%PACK%" )
if errorlevel 1 ( echo Couldn't download the reaction pack. Ask Alex to invite your GitHub account to jarvis-reaction-pack. & pause & exit /b 1 )
xcopy /e /i /y /q "%PACK%\animations\*" "%~dp0client\public\animations\" >nul
xcopy /e /i /y /q "%PACK%\sfx\*" "%~dp0client\public\sfx\" >nul
echo Reaction pack installed (animations + sounds). The next reaction will use it.
timeout /t 5
