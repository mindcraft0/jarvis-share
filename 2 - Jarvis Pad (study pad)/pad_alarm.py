"""⏰ Jarvis Pad alarm (Alex 11/17): pops up on the pad with a message.
  python pad_alarm.py "Time for practical studying!"                      fire now, light
  python pad_alarm.py --level nuclear "OPP practical check-in 2:10!"      fire now, full-screen siren
  python pad_alarm.py --at 11:30 --level light "Switch to practical"      wait until 11:30 today (detached: use pad_alarm_at.ps1)
light   = popup + soft chime + gentle edge flash (stuff that doesn't really matter)
nuclear = full-screen red/white flashing + loud siren until tapped (can't-miss stuff)
Rides the 💬 reply channel with a <!--ALARM:level--> marker; pad.html shows the popup (padAlarm)."""
import argparse, datetime, json, time, urllib.request
import sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # 11/28: emoji in the alarm text crashed the 7:55 alarm on the cp1252 console
except Exception: pass
ap = argparse.ArgumentParser()
ap.add_argument("text"); ap.add_argument("--level", default="light", choices=["light", "nuclear"]); ap.add_argument("--at", default="")
a = ap.parse_args()
if a.at:
    h, m = map(int, a.at.split(":")); now = datetime.datetime.now()
    when = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if when < now: when += datetime.timedelta(days=1)
    print("waiting until", when, flush=True)
    while datetime.datetime.now() < when: time.sleep(min(20, max(0.5, (when - datetime.datetime.now()).total_seconds())))
icon = "🚨" if a.level == "nuclear" else "🔔"
html = f"<!--ALARM:{a.level}--><p>{icon} <b>{a.text}</b></p>"
r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8130/api/reply", json.dumps({"text": html, "html": True}).encode(),
                           headers={"Content-Type": "application/json"}), timeout=10).read()
print("alarm posted", json.loads(r)["id"], a.level, a.text)
