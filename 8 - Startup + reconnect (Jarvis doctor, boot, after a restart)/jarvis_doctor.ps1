# Jarvis Doctor (Claude, 2026-10-20): checks every piece of Alex's Jarvis setup and restarts ONLY what is down or stuck.
#   Double-click "Fix Jarvis.bat"            -> check + fix
#   Fix Jarvis.bat -All                       -> restart the pad server even if it looks fine
# Pieces: Jarvis Pad server (8130), Jarvis server = voice + moves + Hey Jarvis (8100), avatar page (5173) [old Riko Jarvis: + talk loop 8101],
#         Discord bridge (process discord_bridge.py), Jarvis laptop bridge (8110), Tailscale https (auto-fix: starts the app + re-adds the 4 private serve links).
# The Anki mirror (8132) is started by the pad server by itself. Tailscale serve settings are saved and survive reboots.
param([switch]$All)
# ---- turn parts you don't use OFF here ($false = skip the check, no restart attempts)
$UsePad = $true; $UseDiscord = $true; $UseLaptopBridge = $true; $UseTailscale = $true
$ErrorActionPreference = 'SilentlyContinue'
$NEWJ0 = 'D:\Projects\jarvis-avatar'   # <- where you put folder 1 (renamed to jarvis-avatar)
$PAD  = 'D:\Projects\study-pad'
$NEWJ = $NEWJ0
$RIKO = "$NEWJ\helpers"   # Discord bridge + laptop bridge live in helpers\
$OLDJ = $false   # (Alex's PC can switch back to an old Riko build; you can't need to)

# ignore Tailscale's own listener on the same port (tailscale serve) - it made a dead talk loop look OK (2026-10-22)
function Up($port) { [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Where-Object { (Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).Name -notmatch 'tailscale' }) }
function Http($url) { try { (Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 4).StatusCode -eq 200 } catch { $false } }
function KillPort($port) {
  Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    $p = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -in 'python','pythonw','node') { Stop-Process -Id $p.Id -Force; "   stopped stuck $($p.ProcessName) (pid $($p.Id))" }
  }
}
function WaitUp($port, $secs) { for ($i = 0; $i -lt $secs; $i++) { if (Up $port) { return $true }; Start-Sleep 1 }; $false }
function Report($name, $ok) { if ($ok) { Write-Host "  OK    $name" -ForegroundColor Green } else { Write-Host "  DOWN  $name" -ForegroundColor Red } }

Write-Host "`n=== Jarvis Doctor ===`n" -ForegroundColor Cyan
$fixed = @()

if ($UsePad) {
# 1. Jarvis Pad server (the iPad page, slides, quizzes, music stream)
$padOk = (Up 8130) -and (Http 'http://127.0.0.1:8130/api/voice')
Report 'Jarvis Pad server (8130)' $padOk
if (-not $padOk -or $All) {
  KillPort 8130
  Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'pad_server\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  Start-Process -FilePath "$PAD\Start Jarvis Pad.bat" -WorkingDirectory $PAD -WindowStyle Minimized
  $fixed += 'Jarvis Pad server'
}

}
# 2-4. Jarvis voice/avatar/ears. NEW (default): one server on 8100 (voice + moves + 'Hey Jarvis' listener) + page on 5173.
#      OLD (use_old_jarvis.flag): the Riko server 8100 + page 5173 + talk loop 8101.
if (-not $OLDJ) {
  $srvOk = (Up 8100) -and (Http 'http://127.0.0.1:8100/health')
  Report 'Jarvis server - voice, moves, Hey Jarvis (8100)' $srvOk
  $webOk = (Up 5173) -and (Http 'http://127.0.0.1:5173/')
  Report 'Avatar page (5173)' $webOk
  if (-not $srvOk) { KillPort 8100; Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'uvicorn app:app' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force } }
  if (-not $webOk) { KillPort 5173 }
  if (-not $srvOk -or -not $webOk) { Start-Process -FilePath "$NEWJ\Start Jarvis.bat" -ArgumentList 'nobrowser' -WorkingDirectory $NEWJ -WindowStyle Minimized; $fixed += 'Jarvis (new)' }
  try { $vs = Invoke-RestMethod 'http://127.0.0.1:8100/voice_state' -TimeoutSec 4; Report "Hey Jarvis ears (mic: $($vs.state), model loaded: $($vs.models_ready))" ([bool]$vs.models_ready) } catch { }
} else {
  # 2. Alexa server (her voice, /say, animations)
  $srvOk = (Up 8100) -and (Http 'http://127.0.0.1:8100/')
  Report 'Alexa server - voice (8100)' $srvOk
  if (-not $srvOk) {
    KillPort 8100
    Start-Process cmd -ArgumentList '/k title Alexa Server & set "PYTHONUTF8=1" & .venv\Scripts\python.exe -m server.server' -WorkingDirectory $RIKO -WindowStyle Minimized
    $fixed += 'Alexa server'
  }

  # 3. Avatar page (vite) - the 3D Jarvis on the PC and inside the iPad pad
  $webOk = (Up 5173) -and (Http 'http://127.0.0.1:5173/')
  Report 'Avatar page (5173)' $webOk
  if (-not $webOk) {
    KillPort 5173
    Start-Process cmd -ArgumentList '/k title Alexa Web Page && node_modules\.bin\vite --host 127.0.0.1 --port 5173' -WorkingDirectory "$RIKO\client" -WindowStyle Minimized
    $fixed += 'Avatar page'
  }

  # 4. Talk loop ("Hey Jarvis" wake word + the iPad/PC page mic on 8101)
  $talkOk = Up 8101
  Report 'Talk loop / Hey Jarvis (8101)' $talkOk
  if (-not $talkOk) {
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'server\.chat_terminal' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    # NOTE: set "PYTHONUTF8=1" with quotes; `set PYTHONUTF8=1 &&` (trailing space) crashes it.
    Start-Process cmd -ArgumentList '/c title Alexa Talk & set "PYTHONUTF8=1" & .venv\Scripts\python.exe -u -m server.chat_terminal > chat_terminal.log 2>&1' -WorkingDirectory $RIKO -WindowStyle Minimized
    $fixed += 'Talk loop'
  }
}

if ($UseDiscord) {
# 5. Discord bridge (Alex's Discord DMs to "Jarvis" -> Claude's inbox; no port, so look for the process)
$dcOk = [bool](Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'discord_bridge\.py' })
Report 'Discord bridge (DMs to Jarvis)' $dcOk
if (-not $dcOk) {
  Start-Process -FilePath "$RIKO\Start Discord Bridge.bat" -WorkingDirectory $RIKO -WindowStyle Minimized
  $fixed += 'Discord bridge'
}

}
if ($UseLaptopBridge) {
# 6. Jarvis bridge (laptop link, Tailscale-only, port 8110)
$jbOk = Up 8110
Report 'Jarvis laptop bridge (8110)' $jbOk
if (-not $jbOk) {
  Start-Process -FilePath "$RIKO\Start Jarvis bridge.bat" -WorkingDirectory $RIKO -WindowStyle Minimized
  $fixed += 'Jarvis laptop bridge'
}

}
# wait for restarted pieces
if ($fixed) {
  Write-Host "`nRestarting: $($fixed -join ', ') ..." -ForegroundColor Yellow
  if ($fixed -contains 'Avatar page' -and (WaitUp 5173 20)) { Start-Process 'http://127.0.0.1:5173' }   # PC avatar page (her voice at home)
  $null = WaitUp 8130 15; $null = WaitUp 8100 30; if ($OLDJ) { $null = WaitUp 8101 30 }
  Write-Host ''
  Report 'Jarvis Pad server (8130)' ((Up 8130) -and (Http 'http://127.0.0.1:8130/api/voice'))
  if ($OLDJ) { Report 'Alexa server - voice (8100)' (Up 8100) } else { Report 'Jarvis server (8100)' (Http 'http://127.0.0.1:8100/health') }
  Report 'Avatar page (5173)' (Up 5173)
  if ($OLDJ) { Report 'Talk loop / Hey Jarvis (8101)' (Up 8101) }
  Report 'Discord bridge (DMs to Jarvis)' ([bool](Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'discord_bridge\.py' }))
  Report 'Jarvis laptop bridge (8110)' (Up 8110)
}

if ($UseTailscale) {
# 7. Tailscale (the iPad's https address). Auto-fix added 2026-12-17:
#    a) Tailscale app not running -> 'tailscale serve' says 'unexpected state: NoState' -> start the tray app and wait
#    b) serve settings missing -> turn the 4 tailnet-only (private, NOT public funnel) https mappings back on
function TsServeOk { $t = & tailscale serve status 2>&1 | Out-String; $t -match '8130' -and $t -match '5173' -and $t -match '8100' -and $t -match '8101' }
$tsOk = TsServeOk
if (-not $tsOk) {
  $st = & tailscale status 2>&1 | Out-String
  if ($st -match 'NoState|is starting|stopped|not running|failed to connect') {
    Write-Host '   Tailscale app is not running - starting it...' -ForegroundColor Yellow
    $ipn = Join-Path $env:ProgramFiles 'Tailscale\tailscale-ipn.exe'
    if (Test-Path $ipn) { Start-Process $ipn }
    for ($i = 0; $i -lt 20; $i++) { Start-Sleep 2; if ((& tailscale status 2>&1 | Out-String) -notmatch 'NoState|is starting') { break } }
  }
  Write-Host '   Turning the iPad https links back on...' -ForegroundColor Yellow
  & tailscale serve --bg 8130 *> $null
  & tailscale serve --bg --https=5173 http://127.0.0.1:5173 *> $null
  & tailscale serve --bg --https=8100 http://127.0.0.1:8100 *> $null
  & tailscale serve --bg --https=8101 http://127.0.0.1:8101 *> $null
  $tsOk = TsServeOk
}
Report 'Tailscale https for the iPad' $tsOk
if (-not $tsOk) {
  Write-Host '   Still down. Open the Tailscale app (system tray), make sure it says Connected, then run:' -ForegroundColor Yellow
  Write-Host '     tailscale serve --bg 8130'
  Write-Host '     tailscale serve --bg --https=5173 http://127.0.0.1:5173'
  Write-Host '     tailscale serve --bg --https=8100 http://127.0.0.1:8100'
  Write-Host '     tailscale serve --bg --https=8101 http://127.0.0.1:8101'
}

}
Write-Host "`niPad: https://YOUR-PC.YOUR-TAILNET.ts.net  (then refresh the pad and tap Jarvis once)`n" -ForegroundColor Cyan
