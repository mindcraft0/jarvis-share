# 🎵 Keep music going (Alex 11/5, after the alarm: "keep the music playing with the disco lights, just not crazy loud").
# Plays random songs from Music\classical (never "X songs") back to back until "stop_music" appears next to this file or -Minutes pass.
param([int]$Minutes = 90, [int]$Volume = 30, [string]$Folder = "classical")   # -Folder mp3 = his pop library (never "X songs")
if ($Folder -match "X songs") { exit }
$here = $PSScriptRoot; $stop = Join-Path $here "stop_music"; Remove-Item $stop -ErrorAction SilentlyContinue
& "$here\volume.ps1" -Set $Volume | Out-Null
$songs = Get-ChildItem (Join-Path "C:\Users\YOU\Music" $Folder) -Recurse -File -Include *.mp3,*.m4a,*.flac
$end = (Get-Date).AddMinutes($Minutes); $last = $null
while ((Get-Date) -lt $end -and -not (Test-Path $stop)) {
  $s = $songs | Where-Object { $_.FullName -ne $last } | Get-Random; $last = $s.FullName
  $ff = Start-Process ffplay -ArgumentList '-nodisp','-autoexit','-loglevel','quiet','-volume','80',"`"$($s.FullName)`"" -PassThru -WindowStyle Hidden
  while (-not $ff.HasExited) { if ((Test-Path $stop) -or (Get-Date) -gt $end) { Stop-Process -Id $ff.Id -Force -ErrorAction SilentlyContinue; break }; Start-Sleep 2 }
}
Remove-Item $stop -ErrorAction SilentlyContinue
