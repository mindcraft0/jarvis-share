# Stop the wake alarm completely, without touching Alex's own music (added 2026-11-11).
# Alarm songs are tagged '-window_title JARVIS_ALARM_MUSIC'; anything else that is playing is left alone.
# Use this instead of killing nap_alarm.ps1 by hand (that left the alarm song playing on 11/11).
$here = $PSScriptRoot
New-Item -ItemType File -Force (Join-Path $here "stop_alarm") | Out-Null      # a running alarm loop sees this and cleans up (volume, lights) itself
Start-Sleep -Seconds 6
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'nap_alarm\.ps1|wake_alarm_|lights_alarm\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Get-CimInstance Win32_Process -Filter "Name='ffplay.exe'" | Where-Object { $_.CommandLine -like '*JARVIS_ALARM_MUSIC*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Remove-Item (Join-Path $here "alarm_music.pid"), (Join-Path $here "stop_alarm") -ErrorAction SilentlyContinue
try { & python "$here\sleep_journal.py" wake | Out-Null } catch {}   # sleep journal (12/2)
"alarm stopped (your own music untouched)"
