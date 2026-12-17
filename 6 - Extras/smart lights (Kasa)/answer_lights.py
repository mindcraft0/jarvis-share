"""💡 Answer lights (Alex 11/5): while this runs (default 60 min), every quiz or Anki answer flashes the room bulbs:
   right = green, wrong = red (Anki: Again = red, Hard = amber, Good/Easy = green), then the lights go back to how they were.
   python313 answer_lights.py [minutes=60]     stop early: create D:\\Projects\\lights\\stop_answer_lights
Sources: Jarvis Pad quiz answers (pad_server appends to D:\\Projects\\study-pad\\data\\answer_events.jsonl) and
Anki (AnkiConnect 127.0.0.1:8765, polled every 0.8 s for new reviews; skipped if Anki is closed)."""
import asyncio, json, sys, time, urllib.request, keyring
from pathlib import Path
from kasa import Discover, Credentials, Module

HERE = Path(__file__).parent
STOP = HERE / "stop_answer_lights"
EVENTS = Path(r"D:\Projects\study-pad\data\answer_events.jsonl")
MINUTES = float(sys.argv[1]) if len(sys.argv) > 1 else 60
COLORS = {"good": (125, 100), "bad": (0, 100), "hard": (35, 100)}      # hue, saturation


def anki(action, **params):
    try:
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765", json.dumps({"action": action, "version": 6, "params": params}).encode()), timeout=0.6)
        return json.loads(r.read()).get("result")
    except Exception:
        return None


def anki_latest_id():
    ids = anki("findCards", query="rated:1")
    if not ids:
        return 0
    revs = anki("getReviewsOfCards", cards=ids[-200:]) or {}
    return max((r["id"] for lst in revs.values() for r in lst), default=0)


async def main():
    c = Credentials(keyring.get_password("kasa-lights", "username"), keyring.get_password("kasa-lights", "password"))
    ips = json.loads((HERE / "bulbs.json").read_text())
    async def one(ip):
        for _ in range(3):
            try:
                d = await Discover.discover_single(ip, credentials=c, timeout=6); await d.update(); return d
            except Exception:
                await asyncio.sleep(1)
    ds = [d for d in await asyncio.gather(*(one(ip) for ip in ips.values())) if d]
    L = lambda d: d.modules[Module.Light]

    def snapshot():
        out = []
        for d in ds:
            l = L(d)
            out.append((d.is_on, (l.hsv if l.has_feature("hsv") else None), (l.color_temp if l.has_feature("color_temp") else None), l.brightness))
        return out

    async def restore(snap):
        async def r(d, s):
            on, hsv, ct, br = s
            try:
                if not on: await d.turn_off(); return
                if ct: await L(d).set_color_temp(ct, brightness=br, transition=400)
                elif hsv: await L(d).set_hsv(hsv.hue, hsv.saturation, br, transition=400)
            except Exception:
                pass
        await asyncio.gather(*(r(d, s) for d, s in zip(ds, snap)))

    busy = False
    async def flash(kind):
        nonlocal busy
        alive = HERE / "disco_alive"
        if alive.exists() and time.time() - alive.stat().st_mtime < 3:   # 🪩 disco is running: hand it the flash (it shows it, then keeps dancing)
            h, _ = COLORS[kind]
            (HERE / "answer_flash.json").write_text(json.dumps({"hue": h, "until": time.time() + 1.0})); return
        if busy: return                                   # answers faster than the bulbs: skip, don't queue up
        busy = True
        try:
            await asyncio.gather(*(d.update() for d in ds), return_exceptions=True)
            snap = snapshot(); h, sat = COLORS[kind]
            await asyncio.gather(*(L(d).set_hsv(h, sat, 100) for d in ds), return_exceptions=True)
            await asyncio.sleep(0.9)
            await restore(snap)
        finally:
            busy = False

    STOP.unlink(missing_ok=True)
    pos = EVENTS.stat().st_size if EVENTS.exists() else 0       # only answers from now on
    last_rev = anki_latest_id(); last_anki_check = 0
    end = time.time() + MINUTES * 60
    print(f"answer lights ON for {MINUTES:.0f} min, {len(ds)} bulbs", flush=True)
    while time.time() < end and not STOP.exists():
        if EVENTS.exists() and EVENTS.stat().st_size > pos:      # 📝 pad quiz answers
            with EVENTS.open(encoding="utf-8") as f:
                f.seek(pos); lines = f.readlines(); pos = f.tell()
            for ln in lines[-1:]:                                 # only the newest
                try: asyncio.create_task(flash("good" if json.loads(ln).get("ok") else "bad"))
                except Exception: pass
        if time.time() - last_anki_check > 0.8:                   # 🃏 Anki reviews
            last_anki_check = time.time()
            ids = anki("findCards", query="rated:1")
            if ids is None: last_anki_check = time.time() + 8   # Anki closed: check again in ~9 s, so pad flashes stay instant
            if ids:
                revs = anki("getReviewsOfCards", cards=ids[-200:]) or {}
                new = sorted((r for lst in revs.values() for r in lst if r["id"] > last_rev), key=lambda r: r["id"])
                if new:
                    last_rev = new[-1]["id"]; ease = new[-1].get("ease", 3)
                    asyncio.create_task(flash("bad" if ease == 1 else "hard" if ease == 2 else "good"))
        await asyncio.sleep(0.25)
    STOP.unlink(missing_ok=True)
    for d in ds:
        try: await d.disconnect()
        except Exception: pass
    print("answer lights off", flush=True)

asyncio.run(main())
