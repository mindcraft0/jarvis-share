"""🌈 Light show on all 4 bulbs (Alex 11/5). python show.py [seconds]  — rainbow chase, strobe, sunset; ends on all on, warm."""
import asyncio, json, sys, keyring
from pathlib import Path
from kasa import Discover, Credentials, Module

async def main(secs):
    c = Credentials(keyring.get_password("kasa-lights", "username"), keyring.get_password("kasa-lights", "password"))
    ips = json.loads(Path(__file__).with_name("bulbs.json").read_text())
    async def one(ip):
        d = await Discover.discover_single(ip, credentials=c, timeout=6); await d.update(); return d
    ds = sorted(await asyncio.gather(*(one(ip) for ip in ips.values())), key=lambda d: d.alias.lower())   # closet, room 1, 2, 3
    L = lambda d: d.modules[Module.Light]
    async def each(f): await asyncio.gather(*(f(i, d) for i, d in enumerate(ds)))
    await each(lambda i, d: d.turn_on())
    # 1) rainbow chase: each bulb a different hue, rotating
    t, step = 0, 0
    while t < secs * 0.45:
        await each(lambda i, d: L(d).set_hsv((step * 30 + i * 90) % 360, 100, 100, transition=300))
        step += 1; t += 0.45; await asyncio.sleep(0.45)
    # 2) strobe ping-pong: magenta / cyan swapping
    for k in range(8):
        await each(lambda i, d: L(d).set_hsv(300 if (i + k) % 2 else 185, 100, 100 if (i + k) % 2 else 15))
        await asyncio.sleep(0.3)
    # 3) all together breathing through colors
    for hue in (0, 40, 120, 200, 270, 330):
        await each(lambda i, d: L(d).set_hsv(hue, 100, 100, transition=600)); await asyncio.sleep(0.7)
        await each(lambda i, d: L(d).set_hsv(hue, 100, 20, transition=500)); await asyncio.sleep(0.55)
    # 4) sunset finish: warm orange → cozy warm white, all on
    await each(lambda i, d: L(d).set_hsv(25, 90, 90, transition=1200)); await asyncio.sleep(1.4)
    await each(lambda i, d: L(d).set_color_temp(4500, brightness=100, transition=1500)); await asyncio.sleep(1.6)
    for d in ds: await d.disconnect()
    print("show done")

asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 12))
