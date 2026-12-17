# 🔊 PC sound check / set (Claude for Alex, 2026-10-29: "get a feel for the land: computer, and each app").
#   volume.ps1                     -> master volume %, mute, and EVERY app playing sound: its own mixer volume + how loud it is right now
#   volume.ps1 -Set 80             -> master volume to 80% (and unmute)
#   volume.ps1 -App chrome -To 40  -> that app's mixer volume to 40% (name = part of the process name, e.g. chrome, msedge, python, ffplay)
# Peak numbers are the app's signal (before the master volume): 0 = silent, ~0.1 quiet, ~0.3 normal, 0.6+ loud.
# The YouTube TAB's own volume is separate (YouTube player slider): Claude reads/sets that through Chrome.
param([int]$Set = -1, [string]$App = "", [int]$To = -1)
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices; using System.Collections.Generic;
[ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume { int f(); int g(); int h(); int i(); int SetMasterVolumeLevelScalar(float level, Guid ctx); int j(); int GetMasterVolumeLevelScalar(out float level);
  int k(); int l(); int m(); int n(); int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, Guid ctx); int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute); }
[ComImport, Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioMeterInformation { int GetPeakValue(out float peak); }
[ComImport, Guid("87CE5498-68D6-44E5-9215-6F38BC380EB5"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISimpleAudioVolume { int SetMasterVolume(float level, ref Guid ctx); int GetMasterVolume(out float level); int SetMute([MarshalAs(UnmanagedType.Bool)] bool m, ref Guid ctx); int GetMute([MarshalAs(UnmanagedType.Bool)] out bool m); }
[ComImport, Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionControl2 { int GetState(out int s); int a1(); int a2(); int a3(); int a4(); int a5(); int a6(); int a7(); int a8();
  int GetSessionIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id); int GetSessionInstanceIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id); int GetProcessId(out uint pid); }
[ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionEnumerator { int GetCount(out int n); int GetSession(int i, out IAudioSessionControl2 s); }
[ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioSessionManager2 { int b1(); int b2(); int GetSessionEnumerator(out IAudioSessionEnumerator e); }
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { int Activate(ref Guid id, int clsCtx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { int f(); int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice ep); }
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator { }
public class SessionInfo { public uint Pid; public float Vol; public bool Mute; public float Peak; public int State; }
public static class Snd {
  static IMMDevice Dev() { var en = (IMMDeviceEnumerator)(new MMDeviceEnumerator()); IMMDevice d; en.GetDefaultAudioEndpoint(0, 1, out d); return d; }
  static object Act(Guid iid) { object o; Dev().Activate(ref iid, 23, IntPtr.Zero, out o); return o; }
  static IAudioEndpointVolume Ep() { return (IAudioEndpointVolume)Act(typeof(IAudioEndpointVolume).GUID); }
  public static float Get() { float v; Ep().GetMasterVolumeLevelScalar(out v); return v; }
  public static bool Muted() { bool m; Ep().GetMute(out m); return m; }
  public static void Set(float v) { var e = Ep(); e.SetMute(false, Guid.Empty); e.SetMasterVolumeLevelScalar(v, Guid.Empty); }
  public static float Peak() { float p; ((IAudioMeterInformation)Act(typeof(IAudioMeterInformation).GUID)).GetPeakValue(out p); return p; }
  public static List<SessionInfo> Sessions() {
    var mgr = (IAudioSessionManager2)Act(typeof(IAudioSessionManager2).GUID); IAudioSessionEnumerator en; mgr.GetSessionEnumerator(out en);
    int n; en.GetCount(out n); var list = new List<SessionInfo>();
    for (int i = 0; i < n; i++) { IAudioSessionControl2 c; en.GetSession(i, out c); var s = new SessionInfo();
      c.GetProcessId(out s.Pid); c.GetState(out s.State);
      var sv = (ISimpleAudioVolume)c; sv.GetMasterVolume(out s.Vol); sv.GetMute(out s.Mute);
      ((IAudioMeterInformation)c).GetPeakValue(out s.Peak); list.Add(s); }
    return list; }
  public static int SetApp(uint pid, float v) { var mgr = (IAudioSessionManager2)Act(typeof(IAudioSessionManager2).GUID); IAudioSessionEnumerator en; mgr.GetSessionEnumerator(out en);
    int n, hit = 0; en.GetCount(out n); Guid g = Guid.Empty;
    for (int i = 0; i < n; i++) { IAudioSessionControl2 c; en.GetSession(i, out c); uint p; c.GetProcessId(out p); if (p == pid) { var sv = (ISimpleAudioVolume)c; sv.SetMute(false, ref g); sv.SetMasterVolume(v, ref g); hit++; } }
    return hit; }
}
"@
function PName($procId) { if ($procId -eq 0) { return 'System sounds' } try { (Get-Process -Id $procId -ErrorAction Stop).ProcessName } catch { "pid $procId" } }
if ($Set -ge 0) { [Snd]::Set([Math]::Min(100, $Set) / 100.0) }
if ($App -and $To -ge 0) {
  $n = 0; foreach ($s in [Snd]::Sessions()) { if ((PName $s.Pid) -like "*$App*") { $n += [Snd]::SetApp($s.Pid, [Math]::Min(100, $To) / 100.0) } }
  "set $App -> $To% ($n session(s))"
}
# sample peaks for ~1.5 s so a quiet moment in speech doesn't read as silence
$best = @{}; $master = 0
$perApp = $true
1..15 | ForEach-Object { Start-Sleep -Milliseconds 100; $master = [Math]::Max($master, [Snd]::Peak())
  if ($perApp) { try { foreach ($s in [Snd]::Sessions()) { $k = $s.Pid; if (-not $best[$k] -or $s.Peak -gt $best[$k].Peak) { $best[$k] = $s } } } catch { $perApp = $false } } }
$feel = { param($p) if ($p -lt 0.01) { 'silent' } elseif ($p -lt 0.08) { 'very quiet' } elseif ($p -lt 0.25) { 'quiet' } elseif ($p -lt 0.6) { 'normal' } else { 'loud' } }
"PC master: {0:N0}%{1} | overall output peak {2:N2} ({3})" -f ([Snd]::Get() * 100), $(if ([Snd]::Muted()) { ' MUTED' } else { '' }), $master, (& $feel $master)
if (-not $perApp) { "  (per-app mixer levels not readable from here; YouTube tab volume is checked in Chrome)" }
$best.Values | Sort-Object Peak -Descending | ForEach-Object {
  "  {0,-16} app volume {1,3:N0}%{2}  playing {3:N2} ({4})" -f (PName $_.Pid), ($_.Vol * 100), $(if ($_.Mute) { ' MUTED' } else { '' }), $_.Peak, (& $feel $_.Peak) }
