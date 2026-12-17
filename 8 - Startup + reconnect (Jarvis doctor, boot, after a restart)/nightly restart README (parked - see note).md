# Nightly restart + reconnect (set up 2026-11-24)

Alex wanted the PC to restart once a day and bring everything (and Claude) back by itself.

| Time | What | Where |
|---|---|---|
| 3:30 AM | Restart, unless Alex used the PC in the last 15 min or an alarm is due within 45 min. Pending alarms saved first. | Task Scheduler "Jarvis - nightly restart" → `nightly_restart.ps1` |
| login | Auto-login (Alex's Windows setting), then Startup folder runs: **Jarvis boot services** (`boot_services.bat`: Jarvis Pad, Alexa/Jarvis voice, Jarvis bridge after Tailscale), **Jarvis nightly rearm** (`rearm_after_boot.ps1`: relaunches saved alarms, an overdue one rings now), **Claude (for nightly reconnect)**, plus the older ones (Discord bridge, Glimmerlings, clap lights, Piper, SearXNG, Ollama, Anki remote) | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` |
| ~3:56 AM | Claude scheduled task **nightly-reconnect**: checks every service, restarts what's down, double-checks alarms, logs a line. No Discord pings at night. | `C:\Users\YOU\.claude\scheduled-tasks\nightly-reconnect` |
| ~4:20 AM | Claude scheduled task **nightly-reconnect-backup**: same, in case a Windows update/slow boot broke the first one | `...\nightly-reconnect-backup` |

- **Log:** `D:\Projects\nightly\nightly.log` (every step writes a line).
- **Test without restarting:** `powershell -File D:\Projects\nightly\nightly_restart.ps1 -DryRun -Force`
- **Cancel a restart in its 60-s countdown:** `shutdown /a`
- **Turn it off:** Task Scheduler → disable "Jarvis - nightly restart" (or `schtasks /Change /TN "Jarvis - nightly restart" /DISABLE`), and disable the two Claude tasks in the app's Scheduled list.
- **Limit:** the Claude reconnect runs bring services back, but they do NOT keep a live Discord/Jarvis inbox watcher running. Messages still get saved by the bridge; replies resume when Alex opens Claude and says "reconnect" (the listener replays anything missed).
- **Needs:** Windows auto-login (Alex set it himself) and the Claude app signed in.
