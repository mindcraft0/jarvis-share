# 🌙 Night mode (Alex 2026-11-05). One call does the whole bedtime routine, so the AI spends almost nothing:
#   goodnight.ps1 -Alarm "07:00" -Tomorrow "DSA-4 at 8, Spanish final at 11" -Win "you made the RCA quizzes and nailed the light setup"
# Steps: pause all media → Jarvis says a short goodnight (affirmation + calm 1-line tomorrow) → lights warm/dim then fade off
#        → Joseph Prince healing scriptures at low volume → wake alarm armed (nap_alarm.ps1 with lights: sunrise → disco → max flash).
# -Alarm ""  = keep whatever alarm is already waiting (or none).   -NoAudio = skip the scriptures.   -Quiet = skip Jarvis talking.
param([string]$Alarm = "", [string]$Tomorrow = "", [string]$Win = "", [switch]$NoAudio, [switch]$Quiet, [int]$SleepVolume = 14, [int]$ScriptureVolume = 11, [int]$Nap = 0)
# v2 2026-11-05 night (Alex: "next bedtime just do all this without me correcting anything"):
#   - stops disco / answer lights / light shows FIRST (they kept turning the lights back on to study white)
#   - lights end fully OFF (verified twice), not just dim
#   - scriptures at ffplay volume 11 (= Alex's pick: 1/4 of 70, then -20%, -20%); system volume untouched by that
#   - right monitor (0) forced OFF even if the night call misses it; left (1) at 20%
#   - -Nap 20 = a nap instead of bedtime: same routine + an alarm in N minutes
$here = $PSScriptRoot
$py = "C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe"
function Say($t) { try { Invoke-RestMethod -Uri http://127.0.0.1:8100/say -Method Post -ContentType 'application/json' -Body (@{ text = $t } | ConvertTo-Json) -TimeoutSec 120 | Out-Null } catch {} }

# 0) stop anything that drives the lights (disco, answer lights, shows) + old scripture loops
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'disco\.py|answer_lights\.py|show\.py|lights_alarm\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
# 👏 clap-disco music (clap_lights.py → clap_music.py shuffles Music\mp3 with ffplay): stop it too (Alex 11/6: it kept playing at bedtime)
New-Item -ItemType File -Force 'D:\Projects\lights\stop_clap_music' | Out-Null
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'clap_music\.py' -or ($_.Name -eq 'ffplay.exe' -and $_.CommandLine -like '*Music\mp3*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
# 🪩 and pause the Disco remote page in Chrome, if it's open (Alex 11/7: triple clap now opens it instead of ffplay)
# 🎵 Jarvis Pad music + DJ Jarvis: stop both (Alex 11/12)
try { Invoke-WebRequest -UseBasicParsing -Method POST -Uri 'http://127.0.0.1:8130/api/pad_music' -ContentType 'application/json' -Body '{"action":"stop_all"}' -TimeoutSec 5 | Out-Null } catch {}
try { Invoke-WebRequest -UseBasicParsing -Method POST -Uri 'http://127.0.0.1:8130/api/disco' -ContentType 'application/json' -Body '{"action":"pause"}' -TimeoutSec 5 | Out-Null } catch {}
Get-CimInstance Win32_Process -Filter "Name='ffplay.exe'" | Where-Object { $_.CommandLine -like '*Joseph Prince*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 1) pause every music/video player
& $py "$here\pause_media.py"

# 2) cozy lights while Jarvis talks
Start-Process $py -ArgumentList '"D:\Projects\lights\lights.py"','night','all' -WindowStyle Hidden -Wait

# 3) Jarvis: a short, warm goodnight. Affirmation first, then ONE calm line about tomorrow (no to-do lists at bedtime).
if (-not $Quiet) {
  $praise = @('Good job today, buddy. Seriously, you showed up and put in the work.',
              'Proud of you today, Alex. Every bit of studying counts, even the slow parts.',
              'You did good today. Rest is part of the work, so let your brain lock it in.',
              'Way to go today, Alex. One more day stronger.') | Get-Random
  $t = "<emote:Waving><expr:relaxed> $praise"
  if ($Win)      { $t += " <emote:Nod Yes><expr:happy> Especially $Win." }
  if ($Tomorrow) { $t += " <emote:Thinking><expr:relaxed> Tomorrow is easy to start: $Tomorrow." }
  if ($Alarm)    { $h = [datetime]::Parse($Alarm).ToString('h:mm tt'); $t += " I'll wake you at $h with a little sunrise." }
  $t += " <emote:Happy Idle><expr:sleepy> Goodnight, Alex. Sleep well."
  Say $t
}

# 3b) monitors dim to night brightness (Alex 11/5); the wake alarm brings them back
Start-Process $py -ArgumentList '"D:\Projects\lights\monitors.py"','night' -WindowStyle Hidden -Wait
Start-Process $py -ArgumentList '"D:\Projects\lights\monitors.py"','off','0' -WindowStyle Hidden -Wait   # the night call sometimes misses the right monitor (VCPError)

# 4) lights fade to off (no jump to darkness)
Start-Process $py -ArgumentList '"D:\Projects\lights\lights.py"','bright','5','all' -WindowStyle Hidden -Wait
Start-Sleep -Seconds 20
Start-Process $py -ArgumentList '"D:\Projects\lights\lights.py"','off','all' -WindowStyle Hidden -Wait
Start-Sleep -Seconds 3
Start-Process $py -ArgumentList '"D:\Projects\lights\lights.py"','off','all' -WindowStyle Hidden -Wait   # twice: a bulb sometimes misses the first call

# 5) wake alarm (replace a waiting one if a new time is given)
if ($Nap -gt 0) {
  Remove-Item "$here\stop_alarm" -ErrorAction SilentlyContinue
  Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"`"$here\nap_alarm.ps1`"",'-Minutes',"$Nap",'-Say',"`"Nap is over, Alex! Time to wake up. You got this.`""
}
if ($Alarm) {
  Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -like '*nap_alarm.ps1*-At*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"`"$here\nap_alarm.ps1`"",'-At',"`"$Alarm`""
}

# 6) healing scriptures, quiet (housemates). The alarm turns the volume back up when it rings.
if (-not $NoAudio) {
  & "$here\volume.ps1" -Set $SleepVolume | Out-Null
  Start-Process ffplay -ArgumentList '-nodisp','-loop','0','-loglevel','quiet','-volume',"$ScriptureVolume","`"$here\Joseph Prince healing scriptures.mp3`"" -WindowStyle Hidden   # 11 = Alex's level (11/5 night); only the scriptures, not Jarvis or the alarm
}
# 7) sleep journal (Alex 12/2): log bedtime; stop_alarm_now.ps1 logs the wake-up
try { $k = if ($Nap) { 'nap' } else { 'night' }; $al = if ($Alarm) { $Alarm } elseif ($Nap) { (Get-Date).AddMinutes($Nap).ToString('HH:mm') } else { '' }; & python "$here\sleep_journal.py" bed $k alarm $al | Out-Null } catch {}
"night mode done" + $(if ($Alarm) { ", alarm $Alarm" } else { "" }) + $(if ($Nap) { ", nap alarm in $Nap min" } else { "" })
