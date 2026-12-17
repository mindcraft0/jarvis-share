"""⏰💡 Wake-up lights for nap_alarm.ps1 (Alex 11/5).
  python lights_alarm.py            sunrise (dim warm → bright, ~60 s) then flashing colors until the stop file exists or 25 min pass
  python lights_alarm.py --test     ~10 s preview of the flashing part, then back to warm white
Stops when "C:\\Users\\YOU\\Music\\sleep + wake\\stop_alarm" appears (Jarvis creates it on "stop alarm"); ends on warm white 80%."""
import asyncio, json, sys, time, keyring
from pathlib import Path
from kasa import Discover, Credentials, Module

STOP = Path(r"C:\Users\YOU\Music\sleep + wake\stop_alarm")
TEST = "--test" in sys.argv
DISCO = "--disco" in sys.argv          # sunrise → disco (music-synced) → max flashing if he's still not up
DISCO_MIN = 8
FLASH = "--flash" in sys.argv          # flash only (no sunrise) until the stop file: for live tests
if "--stop" in sys.argv: STOP = Path(sys.argv[sys.argv.index("--stop") + 1])   # a test uses its own stop file, not the real alarm's

async def main():
    c = Credentials(keyring.get_password("kasa-lights", "username"), keyring.get_password("kasa-lights", "password"))
    ips = json.loads(Path(__file__).with_name("bulbs.json").read_text())
    async def one(ip):
        for _ in range(3):
            try:
                d = await Discover.discover_single(ip, credentials=c, timeout=6); await d.update(); return d
            except Exception:
                await asyncio.sleep(2)
    ds = [d for d in await asyncio.gather(*(one(ip) for ip in ips.values())) if d]
    L = lambda d: d.modules[Module.Light]
    async def each(f):
        await asyncio.gather(*(f(i, d) for i, d in enumerate(ds)), return_exceptions=True)
    stopped = lambda: STOP.exists()
    await each(lambda i, d: d.turn_on())
    if not TEST and not FLASH:                     # 🌅 sunrise first: gentle, so it isn't a jump-scare
        await each(lambda i, d: L(d).set_color_temp(2500, brightness=5))
        for b in (15, 30, 50, 75, 100):
            if stopped(): break
            await each(lambda i, d: L(d).set_color_temp(2500 + b * 30, brightness=b, transition=9000)); await asyncio.sleep(12)
    end = time.time() + (10 if TEST else 25 * 60); k = 0
    if DISCO and not TEST and not stopped():      # 🪩 then disco: the bulbs dance to the alarm music for DISCO_MIN minutes (Alex 11/5)
        for d in ds:
            try: await d.disconnect()
            except Exception: pass
        proc = await asyncio.create_subprocess_exec(sys.executable, str(Path(__file__).with_name("disco.py")), str(DISCO_MIN), "--stop", str(STOP), "--keep")
        await proc.wait()
        if stopped(): return
        ds = [d for d in await asyncio.gather(*(one(ip) for ip in ips.values())) if d]
        await each(lambda i, d: d.turn_on())
    # 🚨 still not up: MAX lights. Full-brightness cool white slamming against red, fast (Alex: "if I don't wake up just switch to flashing max lights on me")
    while time.time() < end and not stopped():
        await each(lambda i, d: L(d).set_color_temp(6500, brightness=100))
        await asyncio.sleep(0.4)
        await each(lambda i, d: L(d).set_hsv(0, 100, 100))
        await asyncio.sleep(0.4)
        k += 1
    await each(lambda i, d: L(d).set_color_temp(4500, brightness=100, transition=1000))
    await asyncio.sleep(1.2)
    for d in ds:
        try: await d.disconnect()
        except Exception: pass
    print("lights alarm done")

asyncio.run(main())
