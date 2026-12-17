"""🖥️ Alex's monitor brightness + power over DDC/CI (Alex 11/5).
   python313 monitors.py              → show both
   python313 monitors.py 40           → both to 40%        python313 monitors.py 40 0  → only monitor 0
   python313 monitors.py off 0 | on 0 → turn a monitor off / back on (soft power, Windows still sees it)
   python313 monitors.py night        → right monitor OFF, main monitor 20%
   python313 monitors.py day          → both on, 90% / 100%
Monitor 0 = Acer E2070SWHN (20") = his RIGHT, secondary monitor (day 90%, night OFF).
Monitor 1 = Acer SB220Q (22") = his LEFT, MAIN monitor (day 100%, night 20%)."""
import sys
import time
from monitorcontrol import get_monitors, PowerMode

DAY = [90, 100]          # [right/secondary, left/main]
NIGHT = [None, 20]       # None = power off
ms = get_monitors()


def power(i, on):
    with ms[i]:
        ms[i].set_power_mode(PowerMode.on if on else PowerMode.off_soft)


def bright(i, v):
    with ms[i]:
        ms[i].set_luminance(max(0, min(100, int(v))))


def show():
    for i, m in enumerate(ms):
        try:
            with m:
                pm = m.get_power_mode()
                print(f"monitor {i}: {m.get_luminance()}%  power={'on' if int(getattr(pm, 'value', pm)) == 1 else 'off'}")
        except Exception as e:
            print(f"monitor {i}: no reply ({type(e).__name__})")


a = sys.argv[1:]
if not a:
    show(); sys.exit()
cmd = a[0]
if cmd in ("off", "on"):
    for i in ([int(a[1])] if len(a) > 1 else range(len(ms))):
        power(i, cmd == "on")
elif cmd == "day":
    for i in range(len(DAY)):
        power(i, True)
    for i, v in enumerate(DAY):            # a monitor waking from off ignores commands for ~10 s: keep retrying for up to 25 s
        for _ in range(25):
            try:
                bright(i, v); break
            except Exception:
                time.sleep(1)
elif cmd == "night":
    for i, v in enumerate(NIGHT):
        if v is None:
            power(i, False)
        else:
            bright(i, v)
else:
    only = int(a[1]) if len(a) > 1 else None
    for i in range(len(ms)):
        if only is None or i == only:
            bright(i, int(cmd))
show()
