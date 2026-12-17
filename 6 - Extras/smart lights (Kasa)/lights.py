"""Control Alex's Kasa bulbs locally.  python lights.py list | study (default: 4500 K white 100%) | night (2700 K 40%) | on|off [target] | color <name|hue> [target] [bright] | bright <0-100> [target] | white [kelvin] [target] | flash [color] [target]
target: room (the 3 fan bulbs, default), closet, all, or part of a bulb name. Login comes from Windows Credential Manager (save_kasa_login.bat)."""
import asyncio, sys, json, keyring
from pathlib import Path
from kasa import Discover, Credentials, Module
CACHE = Path(__file__).with_name("bulbs.json")
COLORS = {"red": 0, "orange": 30, "yellow": 55, "green": 120, "teal": 170, "cyan": 185, "blue": 225, "purple": 275, "pink": 320, "magenta": 300}
def creds():
    u, p = keyring.get_password("kasa-lights", "username"), keyring.get_password("kasa-lights", "password")
    if not u or not p: sys.exit("No Kasa login saved yet: double-click D:/Projects/lights/save_kasa_login.bat")
    return Credentials(u, p)
async def devices():
    """Talk to the bulbs at their saved addresses (broadcast discovery is flaky on this PC: VPN/Tailscale); rediscover if one moved."""
    c = creds(); known = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    async def one(ip):
        try:
            d = await Discover.discover_single(ip, credentials=c, timeout=6); await d.update(); return d
        except Exception as e:
            print("skip", ip, type(e).__name__); return None
    out = [d for d in await asyncio.gather(*(one(ip) for ip in known.values())) if d]
    if len(out) < max(1, len(known)):
        found = await Discover.discover(credentials=c, timeout=6)
        have = {d.host for d in out}
        for ip, d in found.items():
            if ip not in have:
                try: await d.update(); out.append(d)
                except Exception: pass
    if out: CACHE.write_text(json.dumps({**known, **{d.alias: d.host for d in out}}, indent=1))
    return out
def pick(devs, target):
    t = (target or "room").lower()
    if t == "all": return devs
    if t == "room": return [d for d in devs if "room" in d.alias.lower()]
    return [d for d in devs if t in d.alias.lower()]
async def main(a):
    cmd = a[0] if a else "list"; devs = await devices()
    if cmd == "list":
        for d in sorted(devs, key=lambda d: d.alias.lower()): print(f"{d.alias:28} {d.host:15} {'on' if d.is_on else 'off'}")
        return
    args = a[1:]
    if cmd in ("on", "off"):
        for d in pick(devs, args[0] if args else None): await (d.turn_on() if cmd == "on" else d.turn_off())
    elif cmd == "bright":
        for d in pick(devs, args[1] if len(args) > 1 else None): await d.turn_on(); await d.modules[Module.Light].set_brightness(int(args[0]))
    elif cmd == "color":
        hue = COLORS.get(args[0].lower(), None); hue = int(args[0]) if hue is None else hue
        br = int(args[2]) if len(args) > 2 else 80
        for d in pick(devs, args[1] if len(args) > 1 else None): await d.turn_on(); await d.modules[Module.Light].set_hsv(hue, 100, br)
    elif cmd == "white":
        k = int(args[0]) if args else 4000
        for d in pick(devs, args[1] if len(args) > 1 else None): await d.turn_on(); await d.modules[Module.Light].set_color_temp(k)
    elif cmd in ("study", "default"):      # 📚 Alex's default: neutral-cool white 4500 K, full brightness (alert, true colors on slides/paper)
        for d in pick(devs, args[0] if args else "room"): await d.turn_on(); await d.modules[Module.Light].set_color_temp(4500, brightness=100)
    elif cmd in ("night", "wind-down"):    # 🌙 last hour before bed: warm + dim so it doesn't fight sleep
        for d in pick(devs, args[0] if args else "room"): await d.turn_on(); await d.modules[Module.Light].set_color_temp(2700, brightness=40)
    elif cmd == "flash":
        hue = COLORS.get((args[0] if args else "blue").lower(), 225); ds = pick(devs, args[1] if len(args) > 1 else None)
        before = [(d, d.is_on, d.modules[Module.Light].hsv if d.modules[Module.Light].has_feature("hsv") else None, d.modules[Module.Light].brightness) for d in ds]
        for _ in range(3):
            for d in ds: await d.turn_on(); await d.modules[Module.Light].set_hsv(hue, 100, 100)
            await asyncio.sleep(0.6)
            for d in ds: await d.modules[Module.Light].set_brightness(5)
            await asyncio.sleep(0.6)
        for d, on, hsv, br in before:
            if hsv: await d.modules[Module.Light].set_hsv(hsv.hue, hsv.saturation, br or hsv.value)
            if not on: await d.turn_off()
    for d in devs:
        try: await d.disconnect()
        except Exception: pass
    print("ok")
asyncio.run(main(sys.argv[1:]))
