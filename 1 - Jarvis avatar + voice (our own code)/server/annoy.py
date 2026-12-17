"""Annoy-Alex mode: the break is over and he still hasn't answered a card -> get his attention for
up to 10 minutes, then give up. Pure script (no AI, no tokens). Started by the Jarvis Avatar server
(breaks.py); stops the moment he answers an Anki card or presses A/B on the remote
(the server writes annoy_stop), or after MAX_MIN minutes.

  * music: random tracks from Music/classical (never "X songs"), ffplay volume ramps 55 -> 75 -> 95
    (housemates: ramp, don't blast)
  * Discord ping every 2 minutes (his phone)
  * Alexa says a nudge every 2 minutes
"""
import json
import random
import subprocess
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOP = HERE / "annoy_stop"
LOG = Path.home() / "Desktop" / "Claude Office" / "Study" / "annoy_log.md"
MUSIC = Path.home() / "Music" / "classical"
DISCORD = (HERE / "discord_webhook.txt").read_text().strip() if (HERE / "discord_webhook.txt").exists() else ""   # private, git-ignored
MAX_MIN = 10
LINES = [
    "Alex! Break's over. Your cards miss you.",
    "Hello? Earth to Alex! Anki time!",
    "I'm going to keep playing music until you answer a card. Just one card!",
    "Your future doctor self is begging you. One more card!",
    "Okay, last warning, then I'm telling Claude you skipped. Kidding. Mostly.",
]


def post(url, body, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "annoy-alex"})
    urllib.request.urlopen(req, timeout=timeout).read()


def log(msg):
    try:
        new = not LOG.exists()
        with open(LOG, "a", encoding="utf-8") as f:
            if new:
                f.write("# Annoy-Alex log (break over, no cards answered)\n\n")
            f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} {msg}\n")
    except OSError:
        pass


def main():
    STOP.unlink(missing_ok=True)
    tracks = [p for p in MUSIC.rglob("*") if p.suffix.lower() in (".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus")]
    random.shuffle(tracks)
    t0 = time.time()
    player, vol, next_ping, i = None, 55, 0.0, 0
    log("started")
    try:
        while time.time() - t0 < MAX_MIN * 60 and not STOP.exists():
            mins = (time.time() - t0) / 60
            want = 55 if mins < 3 else 75 if mins < 6 else 95
            if tracks and (player is None or player.poll() is not None or want != vol):
                if player and player.poll() is None:
                    player.kill()
                vol = want
                player = subprocess.Popen(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-volume", str(vol),
                                           str(tracks[i % len(tracks)])], creationflags=0x08000000)
                i += 1
            if time.time() >= next_ping:
                n = int(mins // 2) + 1
                try:
                    if DISCORD: post(DISCORD, {"content": f"📚⏰ **Break's over, Alex!** Answer one Anki card to make it stop "
                                              f"({n}/5, gives up after {MAX_MIN} min)."})
                except Exception:
                    pass
                try:
                    post("http://127.0.0.1:8200/say", {"text": LINES[min(n - 1, len(LINES) - 1)], "ack": True}, 30)
                except Exception:
                    pass
                next_ping = time.time() + 120
            time.sleep(1)
        stopped = STOP.exists()
        log("stopped: he's back" if stopped else f"gave up after {MAX_MIN} min")
    finally:
        if player and player.poll() is None:
            player.kill()
        STOP.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
