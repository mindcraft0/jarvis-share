"""What are the lights doing right now? (Alex 11/5: 'add a tool so you can see what state the lights are in')
  python lights_status.py         each bulb: on/off, brightness, color/temp + which light scripts are running (disco, alarm flash, answer lights, shows)
  python lights_status.py --stop  also kill every running light script (use when lights won't stop flashing)"""
import asyncio, sys, subprocess, json
sys.argv_ = sys.argv
sys.argv = [sys.argv[0]]
import importlib.util, pathlib
HERE = pathlib.Path(__file__).parent
SCRIPTS = r"disco\.py|answer_lights\.py|show\.py|lights_alarm\.py"

def procs():
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match '%s' -and $_.Name -match 'python' } | "
          "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }") % SCRIPTS
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
    return [l.split("\t", 1) for l in out.splitlines() if "\t" in l]

async def bulbs():
    from kasa import Discover, Module
    import keyring
    spec = importlib.util.spec_from_file_location("L", HERE / "lights.py")
    src = (HERE / "lights.py").read_text(encoding="utf-8").replace("asyncio.run(main(sys.argv[1:]))", "")
    g = {"__name__": "L", "__file__": str(HERE / "lights.py")}; exec(compile(src, "lights.py", "exec"), g)
    devs = await g["devices"]()
    rows = []
    for d in sorted(devs, key=lambda d: d.alias.lower()):
        L = d.modules.get(Module.Light); desc = "off"
        if d.is_on and L:
            br = L.brightness
            hsv = L.hsv if L.has_feature("hsv") else None
            ct = L.color_temp if L.has_feature("color_temp") else 0
            desc = f"ON {br}% " + (f"white {ct}K" if ct else (f"color hue {hsv.hue} sat {hsv.saturation}" if hsv else ""))
        elif d.is_on: desc = "ON"
        rows.append(f"{d.alias:22} {desc}")
        try: await d.disconnect()
        except Exception: pass
    return rows, len(devs)

if __name__ == "__main__":
    stop = "--stop" in sys.argv_
    P = procs()
    if stop:
        for pid, _ in P: subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
    rows, n = asyncio.run(bulbs())
    print("BULBS (%d found of 4):" % n); print("\n".join("  " + r for r in rows) or "  (none answered - a script may be hogging them, try --stop)")
    print("LIGHT SCRIPTS RUNNING:" + ("" if P else " none"))
    for pid, cmd in P:
        name = next((s for s in ["disco.py", "answer_lights.py", "show.py", "lights_alarm.py"] if s in cmd), cmd[-40:])
        what = {"disco.py": "disco (music-synced colors)", "answer_lights.py": "quiz answer lights (green/red)", "show.py": "light show",
                "lights_alarm.py": "ALARM sunrise/flashing"}.get(name, name)
        print(f"  pid {pid}: {what}" + ("  -> KILLED" if stop else ""))
