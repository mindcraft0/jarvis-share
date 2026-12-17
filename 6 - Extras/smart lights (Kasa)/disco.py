"""🪩 Disco mode (Alex 11/5): the 4 Kasa bulbs dance to whatever the PC is playing.
  python disco.py [minutes=30]      stop early: create D:\\Projects\\lights\\stop_disco  (Jarvis does it on "stop disco")
Listens to the PC's speaker output (WASAPI loopback, follows the default device: speakers or earbuds), finds the beat in the
bass, and on every beat jumps the bulbs to new colors; between beats the brightness rides the music. Ends on study light."""
import asyncio, json, random, sys, threading, time, warnings, keyring
from pathlib import Path
import numpy as np
import soundcard as sc
from kasa import Discover, Credentials, Module

warnings.filterwarnings("ignore")
HERE = Path(__file__).parent
STOP = HERE / "stop_disco"
args = [a for i, a in enumerate(sys.argv[1:]) if not a.startswith("--") and not sys.argv[i].startswith("--")]
MINUTES = float(args[0]) if args else 30
opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
MODE = opt("--mode", "music")            # music = bass beats · voice = reacts to talking (podcasts): speech bursts
FLOOR = float(opt("--floor", "8"))       # lowest brightness between beats (8 = moody disco, 45+ = bright/awake)
PALETTE = opt("--palette", "disco")      # disco = all hues · warm · cool · pastel
if "--stop" in sys.argv: STOP = Path(sys.argv[sys.argv.index("--stop") + 1])   # the wake alarm passes its own stop file
KEEP = "--keep" in sys.argv                     # alarm mode: never delete the alarm's stop file (nap_alarm.ps1 watches it)
RATE, BLOCK = 44100, 1024                      # ~23 ms per audio block
state = {"level": 0.0, "beat": 0, "bass": 0.0, "alive": True, "udp_t": 0.0, "layers": None, "layers_t": 0.0, "show": None, "show_t": 0.0}
UDP_PORT = 50555   # 🪩 the Disco remote page sends beats here (via the pad server) BEFORE the music is heard (Alex 11/7: lights lagged the beat)

def listen():
    """Audio thread: running loudness + beat counter from the bass band (40-160 Hz)."""
    freqs = np.fft.rfftfreq(BLOCK, 1 / RATE)
    band = (freqs > 300) & (freqs < 3000) if MODE == "voice" else (freqs > 40) & (freqs < 160)   # voice: syllables live in 300-3000 Hz
    hist, last_beat, peak = [], 0.0, 1e-6
    while state["alive"]:   # 🎧 (Alex 11/11: plugging in headphones froze the lights) reopen when the default output device changes
      try:
        spk = sc.default_speaker()
        mic = sc.get_microphone(spk.name, include_loopback=True)
      except Exception:
        time.sleep(1); continue
      check_t = time.time()
      with mic.recorder(samplerate=RATE, channels=2, blocksize=BLOCK) as rec:
        while state["alive"]:
            if time.time() - check_t > 2:
                check_t = time.time()
                try:
                    if sc.default_speaker().name != spk.name: break      # output switched (speakers ↔ headphones): reopen on the new one
                except Exception: pass
            try: x = rec.record(numframes=BLOCK).mean(axis=1)
            except Exception: break
            if time.time() - state["udp_t"] < 2: continue                 # the Disco remote is feeding beats: it wins (it hears the song early)
            rms = float(np.sqrt(np.mean(x * x)))
            bass = float(np.abs(np.fft.rfft(x * np.hanning(len(x))))[band].sum())
            hist.append(bass); hist[:] = hist[-43:]                      # ~1 s of bass history
            avg = sum(hist) / len(hist)
            peak = max(peak * 0.995, rms)                                 # auto-gain: works at any volume
            state["level"] = min(1.0, rms / peak) if peak > 1e-4 else 0.0
            now = time.time()
            if bass > avg * (1.3 if MODE == "voice" else 1.45) and bass > (0.2 if MODE == "voice" else 0.5) and now - last_beat > (0.35 if MODE == "voice" else 0.22) and rms > 1e-3:
                state["beat"] += 1; last_beat = now

def udp_listen():
    """🪩 Beats from the Disco remote page: 'b <level>' = a beat, 'l <level>' = loudness. While these keep coming, the speaker
    listener above stands aside, so the page can run the music a bit late and the bulbs land exactly on the beat."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: s.bind(("127.0.0.1", UDP_PORT))
    except OSError: return                                                # another disco already has the port
    s.settimeout(0.5)
    while state["alive"]:
        try: data, _ = s.recvfrom(64)
        except Exception: continue
        try:
            kind, val = data.decode().split()[:2]; val = max(0.0, min(1.0, float(val)))
        except Exception: continue
        state["udp_t"] = time.time()
        if kind == "b": state["beat"] += 1; state["level"] = max(state["level"], val)
        elif kind == "l": state["level"] = val
        elif kind == "s":                                                   # 🎨 stem show: drums bass vocals other (AI-separated, from the song's light track)
            try: state["show"] = [max(0.0, min(1.0, float(v))) for v in data.decode().split()[1:6]]; state["show_t"] = time.time()
            except Exception: pass
        elif kind == "m":                                                   # 🎚 layers: one level per bulb (low, low-mid, mid, high)
            try: state["layers"] = [max(0.0, min(1.0, float(v))) for v in data.decode().split()[1:5]]; state["layers_t"] = time.time()
            except Exception: pass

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
    ds.sort(key=lambda d: d.alias.lower())
    L = lambda d: d.modules[Module.Light]
    await asyncio.gather(*(d.turn_on() for d in ds), return_exceptions=True)
    if not KEEP: STOP.unlink(missing_ok=True)
    threading.Thread(target=listen, daemon=True).start()
    threading.Thread(target=udp_listen, daemon=True).start()
    hue, seen, end, last_send, mode = random.randint(0, 359), 0, time.time() + MINUTES * 60, 0.0, 0
    busy = [False] * len(ds)
    async def send(i, d, h, b, sat=None):
        if busy[i]: return                                                # bulb still answering: skip this frame (no lag pile-up)
        busy[i] = True
        try: await L(d).set_hsv(int(h) % 360, int(sat) if sat is not None else (55 if PALETTE == "pastel" else 100), max(1, int(b)))
        except Exception: pass
        finally: busy[i] = False
    quiet_since = time.time()
    energy, jump_t, kicks, flash_t = [], [0.0], [0], [0.0]
    ALIVE, FLASH = HERE / "disco_alive", HERE / "answer_flash.json"   # 💡 answer lights layer on top of disco (Alex 11/5)
    flash_shown = 0
    while time.time() < end and not STOP.exists():
        ALIVE.write_text(str(time.time()))
        try: fl = json.loads(FLASH.read_text()) if FLASH.exists() else None
        except Exception: fl = None
        if fl and time.time() < fl.get("until", 0):              # an answer flash owns the bulbs: show it once, then wait it out
            if flash_shown != fl["until"]:
                flash_shown = fl["until"]
                for d in ds: asyncio.create_task(L(d).set_hsv(int(fl["hue"]), 100, 100))   # direct (not the skip-if-busy send), so a flash is never dropped
            await asyncio.sleep(0.05); continue
        lv, beat = state["level"], state["beat"]
        sh = state["show"] if time.time() - state["show_t"] < 1 else None
        if sh:   # 🎨 STEM SHOW v3 (Alex 11/7): BRIGHTNESS = the beat (flash, fade to the bass floor) · COLOR = the singer's melody
            dr, ba, vo, ot = sh[:4]; vh = sh[4] if len(sh) > 4 else 0.0
            vhue = (0 + 280 * vh) % 360                                         # low note = red/orange … high note = blue/violet
            hue = vhue if vo > 0.15 else hue                                    # nobody singing → hold the last color
            sat = 35 + 65 * vo                                                  # louder singing = richer color
            if beat != seen:                                                    # 🥁 beat: full flash
                seen = beat; flash_t[0] = time.time()
                for i, d in enumerate(ds): asyncio.create_task(L(d).set_hsv(int(hue + i * 8) % 360, int(sat), 100))   # direct: never skip a beat
                last_send = time.time()
            elif time.time() - last_send > 0.12 and time.time() - flash_t[0] > 0.15:   # between beats: down to the bass floor, color keeps following the voice
                floor = 5 + 35 * ba
                for i, d in enumerate(ds): asyncio.create_task(send(i, d, hue + i * 8, floor, sat))
                last_send = time.time()
            if lv > 0.05 or sum(sh[:4]) > 0.2: quiet_since = time.time()
            await asyncio.sleep(0.02); continue
        if beat != seen:                                                  # 🥁 beat: jump colors
            seen = beat
            if beat % 16 == 0: mode = (mode + 1) % 3                       # change the pattern every 16 beats
            hue = (hue + random.choice((60, 90, 120, 150))) % 360
            if PALETTE != "disco":       # keep hues inside the chosen family
                lo, hi = {"warm": (0, 60), "cool": (170, 280), "pastel": (0, 360)}[PALETTE]; hue = lo + hue % (hi - lo)
            for i, d in enumerate(ds):
                h = hue if mode == 0 else hue + i * 90 if mode == 1 else hue + (180 if (beat + i) % 2 else 0)
                asyncio.create_task(send(i, d, h, 100))
            last_send = time.time()
        elif time.time() - last_send > 0.12:                              # between beats: brightness rides the music
            lay = state["layers"] if time.time() - state["layers_t"] < 1 else None
            b = FLOOR + (100 - FLOOR) * min(1.0, lv * 1.1)
            for i, d in enumerate(ds):
                if lay:   # 🎚 layers mode (Alex 11/7): each bulb follows its own layer (kick/bass · low-mid · vocals · hi-hats), own color
                    asyncio.create_task(send(i, d, hue + i * 90, FLOOR + (100 - FLOOR) * lay[i % len(lay)]))
                    continue
                h = hue if mode == 0 else hue + i * 90 if mode == 1 else hue + (180 if i % 2 else 0)
                asyncio.create_task(send(i, d, h, b))
            last_send = time.time()
        if lv > 0.05: quiet_since = time.time()
        await asyncio.sleep(0.03)
    state["alive"] = False
    (HERE / "disco_alive").unlink(missing_ok=True)
    await asyncio.sleep(1.0)                                              # let any in-flight disco command finish first
    for attempt in range(3):   # 💡 back to the normal study light, retried (Alex 11/7: once a bulb stayed on its disco color)
        res = await asyncio.gather(*(L(d).set_color_temp(4500, brightness=100, transition=800) for d in ds), return_exceptions=True)
        await asyncio.sleep(1.2)
        try: await asyncio.gather(*(d.update() for d in ds), return_exceptions=True)
        except Exception: pass
        if all(not isinstance(r, Exception) and getattr(L(d), "color_temp", 0) == 4500 for r, d in zip(res, ds)): break
    for d in ds:
        try: await d.disconnect()
        except Exception: pass
    if not KEEP: STOP.unlink(missing_ok=True)
    print("disco done")

asyncio.run(main())
