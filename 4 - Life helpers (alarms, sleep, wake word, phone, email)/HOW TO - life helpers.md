# Life helpers: how Jarvis does them

## ⏰ Alarms and naps (`alarms + sleep journal/`, Windows PowerShell)
- **`nap_alarm.ps1 -Minutes 20`** (or `-At 06:30`, `-Say "text"`): a gentle wake-up.
  - It starts quiet, with flashing smart lights for the first 5 minutes.
  - Then it gets loud: a random song plus the AI's voice.
  - Snoozing is allowed. `stop_alarm_now.ps1` stops everything.
- **`goodnight.ps1`** is bedtime mode:
  - turns the lights off and turns off one monitor;
  - plays a calming audio loop quietly (bring your own audio file and change the path);
  - arms the next morning's alarm: `-Alarm "06:30" -Tomorrow`, or `-Nap 20 -Quiet`.
- **The lights** are Kasa smart bulbs controlled with `python-kasa`. Remove those lines if you don't have them.
- **Edit before use:** music folder paths, the voice server URL (`http://127.0.0.1:8100/say` is the Riko/Jarvis voice), and the light commands.
- **Tip from experience:** the AI should check how long the nap really was and count sleep cycles (about 90 min each, plus about 15 min to fall asleep). Setting an alarm at the end of a cycle makes waking up much easier.

## 😴 Sleep journal (`sleep_journal.py`)
- `goodnight.ps1` logs **bed** time and `stop_alarm_now.ps1` logs **wake** time, both automatically.
- Estimated sleep = time in bed minus about 20 minutes.
- It writes a JSON file plus a Markdown table, with "last night" and a 7-day average. Change the output path at the top.

## 👂 Wake word (`wake word/listen.py`)
- Uses **openWakeWord** (free, local, offline): `pip install openwakeword sounddevice`.
- The built-in models include "alexa" and "hey jarvis". Run the .bat file and say the word.
- In the avatar build, `server/asr/wake_recorder.py` plus `wake_calibrate.py` (main folder) tune the trigger threshold. 0.5 worked well.
- Log near-misses so you can tune it. The page mic and the raw PC mic behave differently.

## 📞 Phone calls (how it's built; private code not included)
- **Twilio** phone number → a webhook on the PC, made public with **Tailscale Funnel** (`tailscale funnel 8443`, pointing at the local `phone_server.py`).
- Audio comes in, goes to local **Whisper** (`asr_server.py`, included, port 8140), then to the AI brain, then Kokoro/Piper TTS, then back down the call.
- **Start order matters:** the ASR server first, then the phone server, then dial. If the ASR server isn't running, the call connects and hangs up at once.
- **Privacy:** Alex's call code holds personal info for phone menus, so it isn't shared. Build yours with a "share nothing personal" default for calls with friends around.
- **Rule:** the AI only calls its owner when asked. Calling anyone else needs approval every time.

## 📧 Email (no code: it's done with AI tools)
- **Gmail:** the AI uses a Gmail connector (search threads, read, make drafts). A scheduled task checks the inbox about 3×/day and summarises what's important.
- **School Outlook:** many schools block forwarding, so the AI reads it in Outlook on the web through the browser.
  - Trick for a whole week at once: search `received>=date`, zoom the page out, then read the page text.
  - School mail goes out from the school account only. Gmail got flagged as spam.
- **Approval rules that keep you safe:**
  - The AI drafts. You approve **in the main chat**, never from the mic or a Discord message, because those can be overheard or faked.
  - Low-stakes sends (study files to classmates) can be pre-approved ahead of time.
  - Important ones (professors, admin, money) always get shown as a full draft first.
- **Owning the chore end to end:** find out who to email, write it, attach the files, send it from the right account, check the Sent folder, and log it.
