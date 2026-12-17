# Alex's nap alarm (set by Jarvis/Claude). v2 2026-10-27: he slept through v1 (one song, PC only).
# Now: PC master volume forced to 100% + unmuted, Jarvis talks on EVERY device (iPad + PC), classical songs keep looping,
# a wake-up line every ~40 s and a Discord ping every ~2 min, until "stop_alarm" exists next to this file (Jarvis makes it
# when Alex says stop) or 25 minutes pass.   Usage: nap_alarm.ps1 -Minutes 30   or   nap_alarm.ps1 -At "21:20"
# v3 2026-10-29: gentle start for earbuds (-StartVolume, default 30%), +RampStep% per minute up to 100%; the iPad speaker is the loud backup.
# v4 2026-11-05: Kasa room lights join in (sunrise, then flashing) unless -NoLights. D:/Projects/lights/lights_alarm.py
# v5 2026-11-05: -Say "..." = a timer alarm (not a wake-up): Jarvis repeats that line instead of the wake-up lines (timer.ps1 uses it).
param([int]$Minutes = 30, [string]$At = "", [switch]$TestVolume, [int]$StartVolume = 30, [int]$RampStep = 15, [switch]$NoLights, [string]$Say = "", [int]$GentleMinutes = 5, [int]$GentleVolume = 12)
Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume { int f(); int g(); int h(); int i(); int SetMasterVolumeLevelScalar(float level, System.Guid ctx); int j(); int GetMasterVolumeLevelScalar(out float level);
  int k(); int l(); int m(); int n(); int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, System.Guid ctx); }
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { int Activate(ref System.Guid id, int clsCtx, int p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { int f(); int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice ep); }
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator { }
public static class Vol {
  static IAudioEndpointVolume Ep() { var en = (IMMDeviceEnumerator)(new MMDeviceEnumerator()); IMMDevice dev; en.GetDefaultAudioEndpoint(0, 1, out dev);
    var iid = typeof(IAudioEndpointVolume).GUID; object o; dev.Activate(ref iid, 23, 0, out o); return (IAudioEndpointVolume)o; }
  public static float Get() { float v; Ep().GetMasterVolumeLevelScalar(out v); return v; }
  public static void Max() { var v = Ep(); v.SetMute(false, System.Guid.Empty); v.SetMasterVolumeLevelScalar(1.0f, System.Guid.Empty); }
  public static void Set(float l) { var v = Ep(); v.SetMute(false, System.Guid.Empty); v.SetMasterVolumeLevelScalar(l, System.Guid.Empty); }
}
"@
if ($TestVolume) { "PC volume now: {0:P0}" -f [Vol]::Get(); exit }

$stop = Join-Path $PSScriptRoot "stop_alarm"; Remove-Item $stop -ErrorAction SilentlyContinue
$when = if ($At) { [datetime]::Today.Add([timespan]::Parse($At)) } else { (Get-Date).AddMinutes($Minutes) }
if ($At -and $when -lt (Get-Date)) { $when = $when.AddDays(1) }   # only a clock time (-At) rolls to tomorrow; -Minutes 0 = ring NOW (bug 11/5: the timer's alarm waited until tomorrow)
while ((Get-Date) -lt $when) { if (Test-Path $stop) { exit }; Start-Sleep -Seconds 10 }

$script:rampStart = $null; $script:gentleEnd = $null
# v6 2026-11-17 (Alex: too loud for the roommates): first $GentleMinutes = flashing lights + quiet music ($GentleVolume%), PC voice only;
# after that the normal ramp (StartVolume% +RampStep%/min → 100%) and Jarvis on the iPad too.
function Gentle { if (-not $script:gentleEnd) { $script:gentleEnd = (Get-Date).AddMinutes($GentleMinutes) }; return ((Get-Date) -lt $script:gentleEnd) }
function LoudPC {   # ramp: StartVolume% at first, +RampStep% every minute, 100% at most (earbuds in = don't blast right away)
  if (Gentle) { try { [Vol]::Set($GentleVolume / 100.0) } catch {}; return }
  if (-not $script:rampStart) { $script:rampStart = Get-Date; try { Invoke-RestMethod -Uri http://127.0.0.1:8100/device_mode -Method Post -ContentType 'application/json' -Body '{"mode":"both"}' | Out-Null } catch {} }
  $lvl = [Math]::Min(100, $StartVolume + $RampStep * [Math]::Floor(((Get-Date) - $script:rampStart).TotalMinutes))
  try { [Vol]::Set($lvl / 100.0) } catch { $w = New-Object -ComObject WScript.Shell; 1..50 | ForEach-Object { $w.SendKeys([char]175) } } }
function Say($t) { try { Invoke-RestMethod -Uri http://127.0.0.1:8100/say -Method Post -ContentType 'application/json' -Body (@{ text = $t } | ConvertTo-Json) -TimeoutSec 60 | Out-Null } catch {} }
function Ping($t) { try { & python "D:\Projects\jarvis-avatar\helpers\discord_reply.py" $t | Out-Null } catch {} }

if (-not $NoLights) { try { Start-Process "C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe" -ArgumentList '"D:\Projects\lights\lights_alarm.py"',$(if ($GentleMinutes -gt 0) { '--flash' } else { '--disco' }) -WindowStyle Hidden } catch {} }   # lights: sunrise then flashing, stops on stop_alarm
Get-CimInstance Win32_Process -Filter "Name='ffplay.exe'" | Where-Object { $_.CommandLine -like '*Joseph Prince*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }   # stop the looping night scriptures
try { Start-Process "C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe" -ArgumentList '"D:\Projects\lights\monitors.py"','day' -WindowStyle Hidden } catch {}   # monitors back to day brightness (Alex 11/5)
$origVol = try { [Vol]::Get() } catch { 0.25 }   # put the PC volume back when the alarm ends (2026-10-30: it stayed at 100% all night)
try { Invoke-RestMethod -Uri http://127.0.0.1:8100/device_mode -Method Post -ContentType 'application/json' -Body $(if ($GentleMinutes -gt 0) { '{"mode":"pc"}' } else { '{"mode":"both"}' }) | Out-Null } catch {}   # gentle phase: PC only; LoudPC switches to iPad AND PC after it
LoudPC
$hr = (Get-Date).Hour; $folder = if ($hr -ge 7 -and $hr -lt 22) { "mp3" } else { "classical" }   # daytime = his pop playlist, night/early morning = classical (Alex 11/5)
$songs = Get-ChildItem (Join-Path "C:\Users\YOU\Music" $folder) -Recurse -File -Include *.mp3,*.m4a,*.flac   # never X songs
$lines = @('<emote:Waving><expr:happy> Alex, wake up! It is time to get up.',
           '<emote:Excited><expr:happy> Rise and shine! Lights are on, time to get up.',
           '<emote:Fist Pump><expr:happy> Alex, up you get! New day, let us go.',
           '<emote:Cheering><expr:happy> Come on Alex, you have got this! Say Jarvis stop alarm when you are up.')
if ($Say) { $lines = @("<emote:Waving><expr:happy> $Say", "<emote:Fist Pump><expr:happy> $Say Say Jarvis stop alarm when you are back.") }   # timer mode
$end = (Get-Date).AddMinutes(25); $k = 0; $ff = $null; $lastPing = [datetime]::MinValue
while ((Get-Date) -lt $end -and -not (Test-Path $stop)) {
  if (-not $ff -or $ff.HasExited) { $s = $songs | Get-Random
    $ff = Start-Process ffplay -ArgumentList '-nodisp','-autoexit','-loglevel','quiet','-volume',$(if (Gentle) { '45' } else { '70' }),'-window_title','JARVIS_ALARM_MUSIC',"`"$($s.FullName)`"" -PassThru -WindowStyle Hidden
    Set-Content (Join-Path $PSScriptRoot "alarm_music.pid") $ff.Id }   # 🏷 tagged (Alex 11/11) so stopping the alarm never touches HIS music
  LoudPC
  Say $lines[$k % $lines.Count]; $k++
  if ((Get-Date) - $lastPing -gt [timespan]::FromMinutes(2)) { Ping $(if ($Say) { "⏰ $Say (say 'Jarvis stop alarm' to stop it)" } else { "⏰ Wake up Alex, it's time! (say 'Jarvis stop alarm' to stop it)" }); $lastPing = Get-Date }
  for ($i = 0; $i -lt 8 -and -not (Test-Path $stop); $i++) { Start-Sleep -Seconds 5 }
}
if ($ff -and -not $ff.HasExited) { Stop-Process -Id $ff.Id -Force -ErrorAction SilentlyContinue }
Get-CimInstance Win32_Process -Filter "Name='ffplay.exe'" | Where-Object { $_.CommandLine -like '*JARVIS_ALARM_MUSIC*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }   # any tagged alarm song left over
Remove-Item (Join-Path $PSScriptRoot "alarm_music.pid") -ErrorAction SilentlyContinue
try { Invoke-RestMethod -Uri http://127.0.0.1:8100/device_mode -Method Post -ContentType 'application/json' -Body '{"mode":"auto"}' | Out-Null } catch {}
try { [Vol]::Set([Math]::Min([double]$origVol, 0.5)) } catch {}   # never leave it blasting (cap the restore at 50%)
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'lights_alarm\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }   # 11/5 fix: the flasher sometimes missed the stop file (removed too fast) and kept flashing
Remove-Item $stop -ErrorAction SilentlyContinue
