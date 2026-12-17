"""🃏 Flash cards on Alex's study pad (Alex 2026-11-09: "a new sticky note type called flash cards").

  python pad_flash.py deck.json [--pin-path <pdf under hdm/>] [--pin-page n] [--pin-x .80] [--pin-y .45] [--no-pin]
  deck.json = {"title": "TBL-7 acronyms", "cards": [{"front": "CO", "back": "Cardiac Output", "extra": "blood out per minute · 5 L/min"}, ...]}

Saved as data/quizzes/flash_<slug>.json ("type": "flash") so the pad loads it through /api/quizfile like any quiz,
and pinned as a lilac 🃏 post-it (mark t="quiz", kind="flash"). Scores go through /api/quiz_result (⭐ on the post-it).
Pinning the same deck on several pages is fine: run it once per page (same file, one sticky per page).
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
args = sys.argv[1:]
src = args[0]
deck = json.loads(Path(src).read_text(encoding="utf-8") if Path(src).is_file() else src)
assert deck.get("cards"), "deck needs cards: [{front, back, extra?}]"
for c in deck["cards"]:
    assert c.get("front") and c.get("back"), c


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


slug = "flash_" + (re.sub(r"[^a-z0-9]+", "_", (deck.get("title") or "deck").lower()).strip("_")[:44] or "deck")
f = DATA / "quizzes" / (slug + ".json")
old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
deck.update({"type": "flash", "items": [], "id": old.get("id") or time.time()})   # keep the id so saved progress survives edits
(DATA / "quizzes").mkdir(exist_ok=True)
f.write_text(json.dumps(deck, ensure_ascii=False), encoding="utf-8")

if "--no-pin" not in args:
    state = json.loads((DATA / "latest.json").read_text())
    path, page = opt("--pin-path", state["path"]), int(opt("--pin-page", state["page"]))
    mf = DATA / "marks" / (hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16] + ".json")
    marks = json.loads(mf.read_text()) if mf.exists() else []
    marks = [m for m in marks if not (m.get("t") == "quiz" and m.get("file") == slug + ".json")]
    label = re.sub(r"^[^A-Za-z0-9]+", "", deck.get("title") or "Flash cards")
    marks.append({"t": "quiz", "kind": "flash", "file": slug + ".json", "label": label,
                  "x": float(opt("--pin-x", 0.84)), "y": float(opt("--pin-y", 0.02)), "w": 0.14})
    mf.write_text(json.dumps(marks))
    print(f"flash deck pinned: {slug} on p{page}".encode("ascii", "replace").decode())
print(f"flash deck saved: {deck.get('title')} ({len(deck['cards'])} cards)".encode("ascii", "replace").decode())
