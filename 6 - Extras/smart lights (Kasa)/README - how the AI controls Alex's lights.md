# Alex's room lights (Kasa smart bulbs): guide for any AI

Set up 2026-11-05 by Claude.

## The bulbs
4 × TP-Link Kasa **KL125** multicolor bulbs, all on Alex's Wi-Fi (XFSETUP-D571):

| Name in the Kasa app | Where | IP (cached in `bulbs.json`) |
|---|---|---|
| clovis alex room 1 / 2 / 3 | the 3 bulbs in his bedroom ceiling fan (target `room`) | 10.0.0.215 / 10.0.0.61 / 10.0.0.76 |
| clovis alex closet | closet (target `closet`) | 10.0.0.206 |

## How to control them (from the PC, locally, no cloud)
```
D:\Projects\lights\lights.bat list
D:\Projects\lights\lights.bat study [target]     (📚 Alex's DEFAULT light: 4500 K neutral-cool white, 100%; the alarm + light show end on this)
D:\Projects\lights\lights.bat night [target]     (🌙 wind-down: 2700 K warm, 40%)
D:\Projects\lights\lights.bat on|off [room|closet|all|<part of a name>]      (default target = room)
D:\Projects\lights\lights.bat color <red|orange|yellow|green|teal|cyan|blue|purple|pink|magenta|0-360> [target] [brightness]
D:\Projects\lights\lights.bat bright <0-100> [target]
D:\Projects\lights\lights.bat white [kelvin, e.g. 2700 warm .. 6500 cool] [target]
D:\Projects\lights\lights.bat flash [color] [target]         (3 flashes, then back to how they were)
"C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe" D:\Projects\lights\show.py [seconds]   (🌈 light show on all 4, ends warm white)
```

## Gotchas (read before debugging)
- **Use Python 3.13**, not the default `python` (3.10). The bulbs use the new KLAP login (`new_klap`), which needs **python-kasa 0.12+**, and that requires Python ≥3.11. Python 3.10 tops out at python-kasa 0.7.7, and it fails with "Server response doesn't match our challenge". `lights.bat` already points at 3.13.
- **Login:** Alex's Kasa account login is stored in **Windows Credential Manager** (keyring service `kasa-lights`). Alex typed it himself through `save_kasa_login.bat`. **Never print, read out or ask for the password.** If you get AuthenticationError, open `save_kasa_login.bat` (`Start-Process`) so he can retype it. The password shows while he types, because he asked for that.
- **Discovery:** broadcast discovery is flaky on this PC (VPN / Tailscale adapters), so the scripts connect straight to the IPs in `bulbs.json` and only fall back to discovery when a bulb doesn't answer. If the router gives a bulb a new IP, run `lights.bat list` and the cache updates itself.
- His Kasa app has **no "Third-Party Compatibility" switch**, so the keyring login is the only way in.
- Harmless "Unclosed connector / client session" lines from aiohttp can be ignored.

## Ideas Alex liked / pitched
Light show on request ("give me a light show" → show.py), a focus color while studying on Jarvis Pad, flashing with the wake-up alarm, and "goodnight" = all off.

## ⏰ Wake-up alarm with lights
`Music\sleep + wake\nap_alarm.ps1 -At "03:00"` (v4) also starts `lights_alarm.py`: a 60 s sunrise (warm → bright), then colored flashing with bright-white breaks, until `Music\sleep + wake\stop_alarm` exists (or 25 min). It ends on the study default (4500 K, 100%). Add `-NoLights` to skip the lights. Preview the flashing with `lights_alarm.py --test` (~10 s). Start the alarm detached (`Start-Process powershell -WindowStyle Hidden ... -File nap_alarm.ps1 -At "HH:mm"`) so it survives the session.

## 🪩 Disco mode + the alarm (added 2026-11-05)
- `python313 D:\Projects\lights\disco.py [minutes]`: the bulbs sync to whatever the PC plays (WASAPI loopback via `soundcard`, beat = bass spikes). Stop early by creating `D:\Projects\lights\stop_disco`. It ends on the study light.
- The alarm runs `lights_alarm.py --disco`: a 60 s sunrise, then disco for 8 min to the alarm music, then 🚨 **max flashing** (6500 K white at 100% against red at 100%, every 0.4 s) if he still isn't up. It stops on `Music\sleep + wake\stop_alarm`. `--flash --stop <file>` is a live flashing test that uses its own stop file, so it doesn't cancel the real alarm.
- If you edit nap_alarm.ps1 while an alarm is waiting, **restart the waiting process**, because it already loaded the old script.

## 🖥️ Monitor brightness (added 2026-11-05)
Both monitors support DDC/CI: monitor 0 = Acer **E2070SWHN** = his **RIGHT, secondary** monitor (day 90%, night 0%), monitor 1 = Acer **SB220Q** = his **LEFT, MAIN** monitor (day 100%, night 20%). "Left/main" = 1, "right/second" = 0. Night mode turns the RIGHT monitor fully OFF (`monitors.py off 0`, DDC soft power) and the main one to 20%; `day` turns it back on. It takes ~10 s to answer after waking, so `day` retries for up to 25 s.
`"C:\Users\YOU\AppData\Local\Programs\Python\Python313\python.exe" D:\Projects\lights\monitors.py` → show both · `... monitors.py 40` → both 40% · `... monitors.py 40 0` → monitor 0 only · `... monitors.py night` (20%) / `day` (90/100).
Uses the `monitorcontrol` package (Python 3.13). Tested 11/5: 90 → 60 → 90 worked on monitor 0.

## 💡 Answer lights (added 2026-11-05)
"Quiz lights" / "answer lights on": `python313 D:\Projects\lights\answer_lights.py [minutes=60]` (start detached; stop early by creating `D:\Projects\lights\stop_answer_lights`).
While it runs, every answer flashes all 4 bulbs for ~1 s, then restores what they were showing:
- **Jarvis Pad quiz:** right = green, wrong = red. pad.html `bubbleReact()` → `POST /api/answer_light {ok}` (pad_server) → appends to `study-pad\data\answer_events.jsonl` → the daemon tails it.
- **Anki:** Again = red, Hard = amber, Good/Easy = green. It polls AnkiConnect (127.0.0.1:8765) for new reviews; if Anki is closed it just skips.
- Answers faster than the bulbs are skipped (no queue). Don't run it together with disco mode, which fights for the colors.
- **Layered with disco (Alex 11/5):** if disco mode is running, answer flashes go ON TOP of it. disco.py writes `disco_alive` every loop. answer_lights.py sees it and writes `answer_flash.json {hue, until}` instead of driving the bulbs itself. Disco shows the flash color for ~1 s, then goes back to dancing. Without disco, answer_lights flashes and restores the lights itself. Anki closed → it only checks Anki every ~9 s, so pad flashes stay fast (~0.6 s).
- **Disco options (11/5):**
  - `--mode voice` reacts to talking (podcasts: 300–3000 Hz bursts) instead of bass beats (`--mode music`, default).
  - `--floor N` = the lowest brightness between beats (8 = moody, 50 = bright "I'm awake and cleaning").
  - `--palette disco|warm|cool|pastel` picks the colors.
  - Example (podcast while cleaning): `disco.py 40 --mode voice --floor 50`.

## What are the lights doing? (added 2026-11-05)
- `python lights_status.py` shows each bulb (on/off, %, white K or color) and which light scripts are running (disco, quiz answer lights, light show, ALARM flasher).
- `python lights_status.py --stop` kills all of those scripts. Use it when the lights will not stop flashing.
- Bug fixed 11/5: the alarm flasher (lights_alarm.py) sometimes missed the stop_alarm file and kept flashing. nap_alarm.ps1 now kills it on stop, and goodnight.ps1 kills it at the start.

## 👏 Clap lights (11/6)
**11/30 fix (Alex: "worked, then one day it broke"):** the old 'echo' rule threw away any 2nd clap under 35% as loud as the 1st (Alex's 2nd clap usually is), and the loudness floor 0.03 was above his softer claps. Now: a clap must *jump* up (`--onset 2`), floor `--min 0.015`, brightness measured over the whole clap. Test any change on the real recording first: `python replay_claps.py claps_alex_1130.wav` (should show 8-9 double claps). Record a new one with `python record_claps.py 60 file.wav`. Old version: `clap_lights.py.bak-1130echo`.
`clap_lights.py` (Python313, run hidden with pythonw): double clap = lights toggle (any on → all off, else study), triple clap = disco on/off. Stop: `--stop` or create `stop_clap`. Tune with `--ratio` / `--min`; every clap candidate is logged in `clap_lights.log` (peak vs room level). Ignores claps while the speakers are loud. Auto-starts at login since 11/15: Startup folder shortcut `Clap lights.lnk` (pythonw, hidden). Delete that shortcut to stop auto-start.

## 🪩 Disco remote page (11/7)
`http://127.0.0.1:8130/disco` (served by the pad server). A triple clap (disco ON) always opens it (if not open) and auto-plays only when no other music is playing; Jarvis's voice doesn't count (Alex 11/8).
- What's on it:
  - a player with song search, over Alex's clean `Music\mp3` folder (never X songs)
  - Disco lights on/off and Normal light buttons
  - ducking: the music pauses while he talks to Jarvis
- **Beat sync:** music is delayed by `delayMs` (localStorage `disco.delay`; Alex's sync test = 300 ms) so the bulbs land on the beat. The page sends beats over UDP 127.0.0.1:50555 via `/api/disco_beat`:
  - `b <lvl>` = a beat
  - `l <lvl>` = level
  - `m a b c d` = 4 layers
  - `s d b v o h` = stem show
- **💥 Reactivity slider:** 1–10, more sway at high settings.
- **🎚 Layers:** each bulb follows one pitch band.
- Server API: `/api/disco` takes `lights_on`, `lights_off`, `study`, `play` and `pause`.
- When disco stops it goes back to the 4500 K study light, retried up to 3 times (one bulb once missed it).
- **Bug fixed 11/7:** Disco "on" did nothing. A local `import subprocess` inside pad_server's do_POST made `subprocess` a local variable. **Never import subprocess inside do_POST/do_GET**: it's imported at the top of the file.

## 🤖 AI stems (Demucs, 11/7): experiment, Alex wasn't sold
- Setup:
  - venv: `D:\Projects\stems` (torch CUDA on the RTX 3060)
  - `stems.py "<song.mp3>"` writes `out\htdemucs\<song>\{drums,bass,vocals,other}.wav` and `tracks\<song>.json`
  - each track has levels at 50 fps, beat times locked to the tempo, and a vocal-pitch hue
  - takes about 15 s per song
- Only **Counting Stars** and **Dynamite** are split. When a song has a track, the Disco page offers two modes:
  - 🎨 Light show: beat = brightness, singer's melody = color
  - 🎚 one bulb per part
- Alex: "leave the others alone". Don't split more songs unless he asks.
