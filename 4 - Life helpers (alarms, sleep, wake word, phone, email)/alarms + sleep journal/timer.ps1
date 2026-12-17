# ⏱️ Timer with a REAL alarm at the end (Alex 11/5: "the thing ended but didn't make a noise — when this stuff ends, use my
# sleeping-alarm logic so I get back to doing my thing"). Opens the countdown window on the side, then when time's up:
# room lights flash, and nap_alarm.ps1 rings (music + Jarvis saying -Say on PC and iPad + Discord pings, volume ramps up)
# until Alex says "Jarvis, stop alarm" (stop_alarm file) or 25 min pass.
#   powershell -File timer.ps1 -Minutes 15 -Label "Shower + protein" -Say "Shower time is up, Alex! Back to studying."
# Start it detached (Start-Process powershell -WindowStyle Hidden ...).
param([int]$Minutes = 25, [string]$Label = "Focus", [string]$Say = "")
$here = $PSScriptRoot
if (-not $Say) { $Say = "Time is up, Alex! $Minutes minutes of $Label are done. Let's get back to it." }
$url = "file:///C:/Users/YOU/Desktop/Claude%20Office/Tools/pomodoro.html?min=$Minutes&label=" + [uri]::EscapeDataString($Label)
Start-Process "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList "--app=$url", "--window-size=380,460", "--window-position=1500,80"
Start-Sleep -Seconds ($Minutes * 60)
try { Start-Process "C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe" -ArgumentList '"D:\Projects\lights\lights.py"','flash','blue','all' -WindowStyle Hidden } catch {}
& "$here\nap_alarm.ps1" -Minutes 0 -NoLights -StartVolume 35 -Say $Say
