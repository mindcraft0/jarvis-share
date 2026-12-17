# Runs at every login (Startup shortcut "Jarvis nightly rearm"). Set up 2026-11-24.
# Relaunches alarms saved by nightly_restart.ps1 so Alex's wake-up alarm survives the 3:30 AM restart.
# An alarm whose time already passed during the restart rings right away (if it was missed by < 3 h).
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$log  = Join-Path $here "nightly.log"
function Log($m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $m" | Add-Content -Path $log -Encoding UTF8 }
$f = Join-Path $here "pending_alarms.json"
Log "BOOT: logged in, rearm check"
if (-not (Test-Path $f)) { exit 0 }
Start-Sleep -Seconds 45   # let audio / network / lights come up
$alarms = @(Get-Content $f -Raw | ConvertFrom-Json)
$py  = "C:\Users\YOU\AppData\Local\Programs\Python\Python310\python.exe"
foreach ($a in $alarms) {
  $cmd = [string]$a.cmd
  $ring = if ($a.ring) { [datetime]$a.ring } else { $null }
  $now = Get-Date
  if ($ring -and $ring -lt $now.AddHours(-3)) { Log "drop stale alarm ($ring): $cmd"; continue }
  $overdue = $ring -and $ring -le $now
  if ($cmd -match 'pad_alarm\.py') {
    # rebuild: python pad_alarm.py <args>
    $args = ($cmd -replace '^.*?pad_alarm\.py"?\s*', '')
    if ($overdue) { $args = $args -replace '--at\s+"?\d{1,2}:\d{2}"?', '' }
    Start-Process -FilePath $py -ArgumentList "`"D:\Projects\study-pad\pad_alarm.py`" $args" -WorkingDirectory "D:\Projects\study-pad" -WindowStyle Hidden
  } else {
    # powershell alarm script: reuse its args, but pin the time
    $script = [regex]::Match($cmd, '"?([A-Z]:\\[^"]+?\.ps1)"?').Groups[1].Value
    $rest = ($cmd -replace '^.*?\.ps1"?\s*', '')
    $rest = $rest -replace '-Minutes\s+\d+', '' -replace '-At\s+"?\d{1,2}:\d{2}"?', ''
    if ($script -match 'nap_alarm\.ps1') {
      if ($overdue) { $rest = "-Minutes 0 $rest" } elseif ($ring) { $rest = "-At `"$($ring.ToString('HH:mm'))`" $rest" }
    }
    Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$script`" $rest"
  }
  Log "re-armed (ring $ring, overdue=$overdue): $cmd"
}
Rename-Item $f ("pending_alarms.done-{0}.json" -f (Get-Date -Format 'yyyyMMdd-HHmm')) -Force
