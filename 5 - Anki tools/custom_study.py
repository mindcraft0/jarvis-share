"""Claude picks the cards for Anki's "Custom Study Session" (Alex, 2026-10-18).

The Ask Jarvis add-on watches for anki_custom_study_request.json (next to the Hey Jarvis inbox),
rebuilds the filtered deck from it and opens it. This script writes that request and waits for the result.

  python custom_study.py next-red [--limit 10] [--under "HDM::WEEK 03"] [--lecture TBL-8]
      10 red (learning/relearning) cards from ONE lecture, so they're related (subdecks only hold a few
      reds each). Picks the first lecture (deck order) that still has red cards, or the one named.
  python custom_study.py reds
      Just list how many red cards each subdeck has.
  python custom_study.py search "<anki search>" [--limit 10]
      Any search you like, e.g. 'deck:"HDM::WEEK 03::HDM TBL-8*" prop:lapses>=2'.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

RIKO = Path(r"D:\Projects\jarvis-avatar\helpers")
REQ, RES = RIKO / "anki_custom_study_request.json", RIKO / "anki_custom_study_result.json"
CUSTOM = "Custom Study Session"


def ac(action, **params):
    req = urllib.request.Request("http://127.0.0.1:8765", json.dumps(
        {"action": action, "version": 6, "params": params}).encode())
    out = json.load(urllib.request.urlopen(req, timeout=60))
    if out.get("error"):
        raise RuntimeError(f"{action}: {out['error']}")
    return out["result"]


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def red_counts(under):
    """{leaf subdeck: red card count}. Anki's deck: search also matches cards that are currently
    borrowed by the Custom Study Session, so those count toward their home subdeck."""
    names = [d for d in ac("deckNames") if d.startswith(under + "::")]
    leaves = [d for d in names if not any(o.startswith(d + "::") for o in names)]
    counts = {}
    for d in sorted(leaves):
        n = len(ac("findCards", query=f'"deck:{d}" is:learn -is:suspended'))
        if n:
            counts[d] = n
    return counts


def build(search, limit):
    RES.unlink(missing_ok=True)
    REQ.write_text(json.dumps({"search": search, "limit": limit, "order": 6, "start": "--start" in sys.argv}), encoding="utf-8")
    for _ in range(40):
        time.sleep(0.5)
        if RES.exists():
            return json.loads(RES.read_text(encoding="utf-8"))
    return {"ok": False, "error": "Anki didn't pick up the request (is Anki open, add-on loaded?)"}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "reds"
    limit = int(arg("--limit", 10))
    under = arg("--under", "HDM::WEEK 03")
    if cmd == "search":
        print(build(sys.argv[2], limit))
        return
    counts = red_counts(under)
    for d, n in counts.items():
        print(f"{n:4}  {d.split('::', 2)[-1]}")
    print(f"{sum(counts.values())} red cards in {len(counts)} subdecks")
    lectures = {}
    for d, n in counts.items():   # subdecks only hold 1-5 reds, so batch by lecture (still all related)
        lec = "::".join(d.split("::")[:3])
        lectures[lec] = lectures.get(lec, 0) + n
    print("by lecture:", {k.split("::")[-1][:20]: v for k, v in lectures.items()})
    if cmd == "next-red" and lectures:
        want = arg("--lecture", "")
        lec = next((l for l in lectures if want and want.lower() in l.lower()), next(iter(lectures)))
        print("building from:", lec)
        print(build(f'"deck:{lec}*" is:learn -is:suspended', limit))


if __name__ == "__main__":
    main()
