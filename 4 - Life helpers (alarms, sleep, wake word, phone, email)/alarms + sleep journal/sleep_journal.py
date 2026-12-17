"""😴 Sleep journal (Alex 12/2: "a sleep journal you fill out when I wake up and stop alarms, of how much sleep I'm actually getting").
  python sleep_journal.py bed  [night|nap] [alarm HH:MM]   <- goodnight.ps1 calls this
  python sleep_journal.py wake                             <- stop_alarm_now.ps1 calls this (snoozes within 90 min just move the wake time)
  python sleep_journal.py add  night "2026-12-02 01:31" "2026-12-02 07:31"   <- fill in a past sleep by hand
  python sleep_journal.py show                             <- print the summary
Estimated sleep = time between bed and final wake minus 20 min to fall asleep (Alex's own number).
Data: Desktop/Claude Office/Health/sleep_journal.json · readable page: Health/Sleep journal.md"""
import json, sys
from datetime import datetime, timedelta
from pathlib import Path
DIR = Path(r"C:\Users\YOU\Desktop\Claude Office\Health"); DIR.mkdir(parents=True, exist_ok=True)
DB, MD = DIR / "sleep_journal.json", DIR / "Sleep journal.md"
FALL = 20
F = "%Y-%m-%d %H:%M"

def load(): return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else []
def save(L):
    DB.write_text(json.dumps(L, indent=1), encoding="utf-8"); render(L)
def mins(e):
    if not e.get("wake"): return None
    return max(0, (datetime.strptime(e["wake"], F) - datetime.strptime(e["bed"], F)).total_seconds() / 60 - FALL)
def hm(m): return f"{int(m // 60)}h {int(m % 60):02d}m"

def render(L):
    rows = []
    for e in reversed(L[-40:]):
        m = mins(e)
        rows.append(f"| {e['bed'][5:]} | {e['kind']} | {e.get('alarm') or ''} | {(e.get('wake') or '…still asleep')[5:] if e.get('wake') else '…still asleep'} | {e.get('snoozes', 0)} | {hm(m) if m is not None else ''} |")
    now = datetime.now(); days = {}
    for e in L:
        m = mins(e)
        if m is None: continue
        d = (datetime.strptime(e["wake"], F)).date()          # credit sleep to the day you woke up
        days[d] = days.get(d, 0) + m
    last7 = [days.get((now - timedelta(days=i)).date(), 0) for i in range(7)]
    have = [m for m in last7 if m]; avg = sum(have) / len(have) if have else 0   # average over days that have entries
    MD.write_text("# 😴 Sleep journal\n\nFilled in automatically: bedtime when Jarvis starts night mode / a nap, wake-up when the alarm is stopped "
                  f"(snoozes move the wake-up). Sleep = time in bed minus {FALL} min to fall asleep.\n\n"
                  f"**Last night + naps (today):** {hm(days.get(now.date(), 0))} · **7-day average:** {hm(avg)} per day (days logged: {len(have)})\n\n"
                  "| Bed | Type | Alarm | Woke | Snoozes | Est. sleep |\n|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n", encoding="utf-8")

def main():
    a = sys.argv[1:] or ["show"]; L = load(); now = datetime.now().strftime(F)
    if a[0] == "bed":
        kind = a[1] if len(a) > 1 and a[1] in ("night", "nap") else "night"
        alarm = a[a.index("alarm") + 1] if "alarm" in a else ""
        if L and not L[-1].get("wake"): L.pop()               # a new bedtime replaces an unfinished one (plan changed before sleeping)
        L.append({"bed": now, "kind": kind, "alarm": alarm}); save(L); print(f"sleep journal: {kind} started {now}")
    elif a[0] == "wake":
        if L and not L[-1].get("wake"):
            L[-1]["wake"] = now
        elif L and L[-1].get("wake") and (datetime.now() - datetime.strptime(L[-1]["wake"], F)) < timedelta(minutes=90):
            L[-1]["wake"] = now; L[-1]["snoozes"] = L[-1].get("snoozes", 0) + 1
        else:
            print("sleep journal: no open sleep to close"); return
        save(L); print(f"sleep journal: woke {now}, est. sleep {hm(mins(L[-1]))}")
    elif a[0] == "add":
        L.append({"bed": a[2], "kind": a[1], "alarm": "", "wake": a[3], "note": "added by hand"}); L.sort(key=lambda e: e["bed"]); save(L); print("added")
    else:
        render(L); print(MD.read_text(encoding="utf-8"))

if __name__ == "__main__": main()
