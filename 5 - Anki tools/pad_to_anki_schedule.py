"""After a pad pass, give Anki credit for it.  Claude, 2026-10-24

Reads the pad's quiz log (D:/Projects/study-pad/data/quiz_results.jsonl) and the "<prefix> anki map.json" that
pad_to_anki.py wrote. For every card whose pad questions you have now answered:
  - all right on the FIRST try (not "I don't know", not a lucky guess)  -> unsuspend + first review due in 1-3 days
  - any miss / "I don't know" / lucky guess                              -> unsuspend as NEW (learn it in Anki normally)
Cards whose pad questions you haven't done yet stay suspended. Safe to re-run after every study session.

  python pad_to_anki_schedule.py "<lecture folder>" "<prefix>" [--dry]
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

RESULTS = Path(r"D:\Projects\study-pad\data\quiz_results.jsonl")
QUIZ = Path(r"D:\Projects\study-pad\data\quizzes")
KIND = {"v": "vocab", "ck": "checks", "ol": "olq", "cq": "cq"}


def anki(action, **params):
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765", json.dumps({"action": action, "version": 6, "params": params}).encode()), timeout=120))
    if r.get("error"):
        raise RuntimeError(f"{action}: {r['error']}")
    return r["result"]


def pad_status(slug):
    """pad id ('c3:ol2') -> 'ok' | 'miss' from the FIRST time each question was answered."""
    titles = {}
    for f in QUIZ.glob(f"quiz_{slug}_c*_*.json"):
        m = re.match(rf"quiz_{slug}_c(\d+)_(\w+)\.json", f.name)
        if m:
            titles[json.loads(f.read_text(encoding="utf-8"))["title"]] = (int(m.group(1)), m.group(2))
    rev = {v: k for k, v in KIND.items()}
    status = {}
    for line in RESULTS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("title") not in titles:
            continue
        n, kind = titles[r["title"]]
        for a in r.get("answers", []):
            pid = f"c{n}:{rev[kind]}{a['i'] + 1}"
            if pid in status:
                continue                                  # first attempt decides
            guess = 0 < a.get("conf", 0) <= 2                # rated 1-2 "how sure?" = a guess, even if right (pad's 🍀 lucky)
            status[pid] = "ok" if a.get("ok") and not a.get("idk") and not guess else "miss"
    return status


def main(folder, prefix, dry=False):
    lec = Path(folder)
    mp = json.loads((lec / "build" / f"{prefix} anki map.json").read_text(encoding="utf-8"))
    st = pad_status(mp["slug"])
    known, learn, wait = [], [], 0
    for x in mp["notes"]:
        ids = [f"c{x['chunk']}:{c}" for c in x["covers"]]
        if not ids or any(i not in st for i in ids):
            wait += 1
        elif all(st[i] == "ok" for i in ids):
            known.append(x["note"])
        else:
            learn.append(x["note"])
    print(f"pad answers found: {len(st)} | cards to start as reviewed: {len(known)} | start as new: {len(learn)} | still waiting: {wait}")
    if dry or not (known or learn):
        return
    kc = anki("findCards", query=" OR ".join(f"nid:{n}" for n in known)) if known else []
    lc = anki("findCards", query=" OR ".join(f"nid:{n}" for n in learn)) if learn else []
    if kc:
        anki("unsuspend", cards=kc)
        anki("setDueDate", cards=kc, days="1-3")         # becomes a review card with its first interval
    if lc:
        anki("unsuspend", cards=lc)
    print(f"done: {len(kc)} cards due in 1-3 days, {len(lc)} new cards unsuspended")


def label_hunt(lec, prefix, dry=False):
    """🎯 Label Hunt -> its image-occlusion cards (io_to_anki.py). Only HIGH-YIELD cards are ever unlocked; same rules."""
    f = lec / "build" / f"{prefix} io map.json"
    if not f.exists():
        return
    mp = json.loads(f.read_text(encoding="utf-8"))
    first = {}                                            # (quiz file, tape n) -> 'ok' | 'miss', first attempt decides
    for line in RESULTS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        qf = r.get("id")
        if qf not in mp["quizzes"]:
            continue
        items = json.loads((QUIZ / qf).read_text(encoding="utf-8"))["items"]
        for a in r.get("answers", []):
            k = (qf, str(a.get("tape") or items[a["i"]]["tape"]))
            if k not in first:
                guess = 0 < a.get("conf", 0) <= 2
                first[k] = "ok" if a.get("ok") and not a.get("idk") and not guess else "miss"
    known = [c["card"] for (qf, n), st in first.items() if st == "ok" and (c := mp["quizzes"][qf].get(n)) and c["hy"]]
    learn = [c["card"] for (qf, n), st in first.items() if st == "miss" and (c := mp["quizzes"][qf].get(n)) and c["hy"]]
    hy = sum(1 for q in mp["quizzes"].values() for c in q.values() if c["hy"])
    print(f"🎯 Label Hunt: {len(known)} high-yield labels start as reviewed, {len(learn)} start as new, {hy - len(known) - len(learn)} still waiting")
    if dry:
        return
    if known:
        anki("unsuspend", cards=known)
        anki("setDueDate", cards=known, days="1-3")
    if learn:
        anki("unsuspend", cards=learn)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--dry"]
    main(*a[:2], dry="--dry" in sys.argv)
    label_hunt(Path(a[0]), a[1], dry="--dry" in sys.argv)
