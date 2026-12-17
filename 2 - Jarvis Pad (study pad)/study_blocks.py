"""⏱ Study-block switcher (Alex 11/8: "the alarm goes off but I keep doing my own thing").
Reads data/plan_today.json. For each block:
  • 10 min before it ends: Jarvis gives a calm heads-up ("land the plane, park ideas in the parking lot").
  • at the switch: the lights change (break = warm amber, study = normal study white), Jarvis says what's next,
    and the NEXT thing opens on the pad by itself (the next not-yet-passed TBL exam, or the block's 'open' PDF).
Run hidden:  pythonw study_blocks.py      stop: create data/stop_blocks
"""
import json, subprocess, sys, time, urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent; DATA = HERE / "data"
PY = sys.executable.replace("pythonw.exe", "python.exe")
LIGHTS = r"D:\Projects\lights\lights.bat"
STOP = DATA / "stop_blocks"; LOG = DATA / "study_blocks.log"

def log(m): LOG.open("a", encoding="utf-8").write(time.strftime("%H:%M:%S ") + m + "\n")
def say(t):
    try: urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100/say", json.dumps({"text": t}).encode(), {"Content-Type": "application/json"}), timeout=20).read()
    except Exception as e: log(f"say failed {e}")
def lights(*a):
    try: subprocess.run(["cmd", "/c", LIGHTS, *a], timeout=40, creationflags=0x08000000)
    except Exception as e: log(f"lights failed {e}")
def mins(s): h, m = map(int, s.split(":")); return h * 60 + m
def status():
    try: return json.load(urllib.request.urlopen("http://127.0.0.1:8130/api/plan", timeout=10))["tbl"]
    except Exception: return {}
def next_tbl(block):
    st = status(); want = block.get("tbl") or []
    if block.get("retake"):   # lowest-scoring (or untaken) TBL first
        cand = sorted(st, key=lambda n: (st[n]["best"] if st[n]["best"] is not None else -1))
        return next((n for n in cand if st[n]["ready"] and (st[n]["best"] is None or st[n]["best"] < 90)), cand[0] if cand else None)
    return next((str(n) for n in want if str(n) in st and (st[str(n)]["best"] is None or st[str(n)]["best"] < 90)), None)
def open_next(block):
    if block["kind"] != "study": return ""
    n = next_tbl(block)
    if n:
        subprocess.Popen([PY, str(HERE / "plan_open.py"), n], cwd=str(HERE), creationflags=0x08000000); return f" TBL {n} exam is open on your pad."
    if block.get("open"):
        subprocess.Popen([PY, str(HERE / "pad_goto.py"), block["open"]["path"], str(block["open"]["page"])], cwd=str(HERE), creationflags=0x08000000); return " It's open on your pad."
    return ""

def main():
    STOP.unlink(missing_ok=True); done = set()
    log("started")
    while not STOP.exists():
        plan = json.loads((DATA / "plan_today.json").read_text(encoding="utf-8"))
        if plan.get("date") != datetime.now().strftime("%Y-%m-%d"): log("plan is not for today, stopping"); break
        now = datetime.now(); nm = now.hour * 60 + now.minute
        for i, b in enumerate(plan["blocks"]):
            s, e = mins(b["start"]), mins(b["end"])
            nxt = plan["blocks"][i + 1] if i + 1 < len(plan["blocks"]) else None
            # heads-up 10 min before a STUDY block ends
            if b["kind"] == "study" and e - 10 <= nm < e and ("warn", i) not in done:
                done.add(("warn", i)); log(f"warn {b['title']}")
                say(f"<emote:Thinking><expr:relaxed> Ten minutes left in this block. Finish the question you're on, and park any side ideas in the parking lot. Next up: {nxt['title'] if nxt else 'done for the day'}.")
            # the switch
            if s <= nm < s + 2 and ("start", i) not in done:
                done.add(("start", i)); log(f"start {b['title']}")
                if b["kind"] == "break":
                    lights("color", "orange", "all", "60")
                    say(f"<emote:Waving><expr:happy> Block done, nice work! {b['title']}. {b.get('how', '')} I'll call you back at {nxt['start'] if nxt else 'the end'}.")
                else:
                    lights("study", "all")
                    extra = open_next(b)
                    say(f"<emote:Fist Pump><expr:happy> Time for: {b['title']}.{extra} {b.get('how', '')}")
        time.sleep(20)
    log("stopped")

if __name__ == "__main__":
    main()
