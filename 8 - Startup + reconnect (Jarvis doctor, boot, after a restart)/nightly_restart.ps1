# Nightly PC restart for Alex's always-on setup (set up 2026-11-24, Alex asked: "set it up and let's try it tonight").
# Run by Task Scheduler "Jarvis - nightly restart" (daily 3:30 AM).
#  1. SKIP if Alex is using the PC (mouse/keyboard in the last 15 min) or an alarm is ringing within 45 min.
#  2. Save every pending alarm (nap_alarm.ps1 / wake_alarm*.ps1 / pad_alarm.py) with its absolute ring time -> pending_alarms.json
#  3. Restart in 60 s. After login, rearm_after_boot.ps1 (Startup) relaunches the alarms; Claude's scheduled
#     "reconnect" tasks (3:45 + 4:15 backup) bring the rest back.
# Test without restarting:  powershell -File nightly_restart.ps1 -DryRun
param([switch]$DryRun, [switch]$Force)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$log  = Join-Path $here "nightly.log"
function Log($m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $m" | Add-Content -Path $log -Encoding UTF8 }

Add-Type @"
using System; using System.Runtime.InteropServices;
public static class Idle {
  [StructLayout(LayoutKind.Sequential)] struct LII { public uint cbSize; public uint dwTime; }
  [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref LII p);
  public static double Minutes() { var l = new LII(); l.cbSize = (uint)Marshal.SizeOf(l); GetLastInputInfo(ref l);
    return ((uint)Environment.TickCount - l.dwTime) / 60000.0; }
}
"@

# SAFETY: without Windows auto-login the PC would sit at the sign-in screen after restarting,
# so nothing (incl. the wake-up alarm) would come back. Never restart in that case.
# Alex keeps his password (11/24): we use ARSO = "sign in and LOCK the last user after a restart"
# (Settings toggle "Use my sign-in info to automatically finish setting up after an update" + policy
#  HKLM\...\Policies\System DisableAutomaticRestartSignOn=0). Plain auto-login also works if ever turned on.
$wl  = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon" -ErrorAction SilentlyContinue
$pol = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" -ErrorAction SilentlyContinue
$arso = ($pol.PSObject.Properties.Name -contains 'DisableAutomaticRestartSignOn') -and ($pol.DisableAutomaticRestartSignOn -eq 0)
$autologon = "$($wl.AutoAdminLogon)" -eq "1"
if (-not $Force -and -not ($arso -or $autologon)) { Log "SKIP: no ARSO policy and no auto-login (would get stuck at the sign-in screen)"; exit 0 }

$idle = [Idle]::Minutes()
if (-not $Force -and $idle -lt 15) { Log "SKIP: Alex active ($([math]::Round($idle,1)) min since last input)"; exit 0 }

# --- find pending alarms ---------------------------------------------------
$alarms = @()
$procs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'nap_alarm\.ps1|wake_alarm.*\.ps1|pad_alarm\.py' }
foreach ($p in $procs) {
  $cl = $p.CommandLine; $when = $null
  if ($cl -match '-At\s+"?(\d{1,2}:\d{2})"?' -or $cl -match '--at\s+"?(\d{1,2}:\d{2})"?') {
    $when = [datetime]::Today.Add([timespan]::Parse($Matches[1])); if ($when -lt (Get-Date)) { $when = $when.AddDays(1) }
  } elseif ($cl -match '-Minutes\s+(\d+)') {
    $when = $p.CreationDate.AddMinutes([int]$Matches[1])
  } elseif ($cl -match 'wake_alarm_(\d{2})(\d{2})') {
    $when = [datetime]::Today.AddHours([int]$Matches[1]).AddMinutes([int]$Matches[2]); if ($when -lt (Get-Date)) { $when = $when.AddDays(1) }
  }
  $alarms += [pscustomobject]@{ pid = $p.ProcessId; cmd = $cl; ring = if ($when) { $when.ToString('o') } else { $null } }
}

# an alarm about to ring (or already ringing) -> don't restart tonight
$soon = $alarms | Where-Object { $_.ring -and ([datetime]$_.ring) -lt (Get-Date).AddMinutes(45) }
if (-not $Force -and $soon) { Log "SKIP: alarm ringing/due within 45 min"; exit 0 }

$alarms | ConvertTo-Json -Depth 3 | Set-Content -Path (Join-Path $here "pending_alarms.json") -Encoding UTF8
Log "saved $($alarms.Count) pending alarm(s); idle $([math]::Round($idle,1)) min"

if ($DryRun) { Log "DRY RUN: would restart now"; Write-Output "DRY RUN OK: $($alarms.Count) alarm(s) saved; would restart."; exit 0 }
Log "RESTARTING in 60 s"
# /g = restart + sign the last user back in and lock (ARSO); falls back to a normal restart if ARSO isn't available
shutdown.exe /g /t 60 /c "Jarvis nightly restart (cancel: shutdown /a)" /d p:4:1
