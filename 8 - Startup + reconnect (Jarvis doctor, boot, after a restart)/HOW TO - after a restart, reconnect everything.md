# 🔌 After the PC restarts: "reconnect to everything"

Alex's routine: after a restart he opens Claude and says **"reconnect to everything"**. Here's what that means, so your AI can do it too.

## 1. Services that should come back by themselves (at login)
`boot_services.bat`, put as a shortcut in the Windows **Startup** folder (`Win+R` → `shell:startup`), starts:
- **Jarvis Pad server** (port 8130)
- **the avatar's voice + brain server** (port 8100) and the avatar page (port 5173)
- **the bridge to other devices**, after **Tailscale** is up
- plus anything else you add: Discord bridge, Piper TTS (5002), Ollama, the Anki remote, smart lights…
`rearm_after_boot.ps1` relaunches any alarms that were waiting before the restart (an overdue one rings right away).

## 2. Check and fix: "Jarvis doctor"
Double-click **`Fix Jarvis.bat`** (it runs `jarvis_doctor.ps1`):
- checks each piece (pad 8130, voice 8100, avatar 5173, talk loop and iPad mic 8101, Discord bridge, Tailscale HTTPS);
- restarts whatever is down and prints a ✅/❌ list.
- `Fix Jarvis.bat -All` restarts the pad server even if it looks fine.

## 3. The AI's own part (the part scripts can't do)
When the human says **"reconnect to everything"**, the AI should:
1. Run **Fix Jarvis** and read the result. Fix anything still ❌ (read its log, restart it).
2. Check the **Discord bridge** is running. Start it if not (`Start Discord Bridge.bat`).
3. **Re-start the inbox watcher** (Claude Code: the Monitor on `claude_listen.sh`). This is the step that's easiest to forget. Without it the AI doesn't notice new Discord or pad messages. The bridge saves messages while the AI isn't watching, and the watcher replays anything missed.
4. Check **Claude in Chrome** is connected, and the connectors (Gmail, Calendar, Drive) if you use them.
5. Check **scheduled tasks** (morning brief, inbox checks, reminders) are still on.
6. Report back in one short list: what was up, what it restarted, and anything that needs the human (e.g. "Tailscale needs you to log in").

## 4. Optional: a nightly auto-restart (parked)
`nightly_restart.ps1` + the README show how Alex's PC once restarted itself at 3:30 AM (skipped if he was active or an alarm was close) and brought everything back.
⚠️ It's **parked**: it needs Windows auto-login, which isn't safe with BitLocker. Read the README before trying it.

## Fix-it from your phone
If something's stuck while you're away: **Chrome Remote Desktop** (see the TIP file) → open the PC → run `Fix Jarvis.bat` or restart Claude.

## 🛠️ Tailscale stuck? (auto-fixed by Jarvis Doctor since 12/17/2026)
**Symptom:** the iPad pad or the avatar panel on the pad shows a broken page, and `tailscale serve ...` says **"unexpected state: NoState"**.
**Cause:** the Tailscale tray app isn't running, so the private iPad links can't start. (The avatar panel on the pad always loads through the Tailscale address, so this breaks it even on the PC.)
**Fix:** just run **Fix Jarvis.bat**. The doctor now:
1. starts the Tailscale app (`C:\Program Files\Tailscale\tailscale-ipn.exe`) and waits for it to connect,
2. turns the 4 **private** (tailnet-only) https links back on: 8130 pad, 5173 avatar, 8100 voice, 8101 talk loop,
3. re-checks and only asks you to do it by hand if it still fails.
These are `tailscale serve` (only your own devices), never `tailscale funnel` (public internet).
