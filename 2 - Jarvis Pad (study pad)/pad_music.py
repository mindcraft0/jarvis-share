"""🎵 Check / stop the Jarvis Pad music + DJ Jarvis from the PC (Alex 11/12).
  python pad_music.py            -> status (playing? DJ on? title, how fresh)
  python pad_music.py stop       -> pause the song
  python pad_music.py dj_off     -> turn DJ Jarvis off
  python pad_music.py stop_all   -> both (goodnight.ps1 does this)
  python pad_music.py dj_hype [vibe words] -> DJ Jarvis on + vibe + play a matching song now"""
import json, sys, urllib.request
act = sys.argv[1] if len(sys.argv) > 1 else None
body = json.dumps(({"action": act, "vibe": " ".join(sys.argv[2:])} if act else {})).encode()   # dj_hype "vibe words"
r = json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8130/api/pad_music", body, {"Content-Type": "application/json"}), timeout=5).read())
s = r.get("state") or {}
age = r.get("age")
print(("sent: " + act + " | ") if act else "", f"pad seen {age}s ago" if age is not None else "pad not reporting (closed?)",
      f"| playing={s.get('playing')} dj={s.get('dj')} stream={s.get('stream')} title={s.get('title','')!r} vibe={s.get('vibe','')!r}")
