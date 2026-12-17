"""Claude's reply to a remote (laptop) event: text + spoken audio, picked up by the laptop's Ask Jarvis add-on.

Usage:  python jarvis_reply.py "Spoken answer, may include <emote:...> tags" [--card CARD_ID] [--voice am_michael]

Synthesizes the text through Alexa's server (POST /tts) into replies_audio/, then appends
{"ts", "text", "audio", "card_id"} to claude_replies.jsonl, which jarvis_bridge.py serves at /replies.
If synthesis fails the text reply still goes out (no audio).
"""
import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPLIES = ROOT / "claude_replies.jsonl"
AUDIO_DIR = ROOT / "replies_audio"

ap = argparse.ArgumentParser()
ap.add_argument("text", nargs="?", default="")
ap.add_argument("--card", type=int)
ap.add_argument("--voice")
ap.add_argument("--cmd", choices=["refresh", "sync"],
                help="no reply text: tell the laptop to redraw the current card (after an edit) or sync")
a = ap.parse_args()

if a.cmd:
    entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "cmd": a.cmd}
    if a.card:
        entry["card_id"] = a.card
    with open(REPLIES, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    print("queued:", json.dumps(entry))
    raise SystemExit

AUDIO_DIR.mkdir(exist_ok=True)
for old in sorted(AUDIO_DIR.glob("reply_*.wav"))[:-50]:   # keep the last 50
    old.unlink(missing_ok=True)

audio_name = None
try:
    body = {"text": a.text}
    if a.voice:
        body["voice"] = a.voice
    req = urllib.request.Request("http://127.0.0.1:8100/tts", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        audio_name = f"reply_{time.strftime('%Y%m%d_%H%M%S')}_{int(time.time() * 1000) % 1000:03d}.wav"
        (AUDIO_DIR / audio_name).write_bytes(r.read())
except Exception as e:
    print(f"tts failed, sending text only: {e}")

entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"),
         "text": re.sub(r"<(emote|expr):[^>]*>\s*", "", a.text).strip()}
if audio_name:
    entry["audio"] = audio_name
if a.card:
    entry["card_id"] = a.card
with open(REPLIES, "a", encoding="utf-8") as f:
    f.write(json.dumps(entry) + "\n")
print("queued:", json.dumps(entry))
