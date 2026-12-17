"""Send Alex a quiz in the study pad's 🧠 side panel (it pops open within ~3 s).

  python pad_quiz.py quiz.json          (or pass the JSON as the argument)
  {"title": "ILS-5: pelvic nodes",
   "items": [{"q": "Lower rectum drains to?", "choices": ["Internal iliac", "Superficial inguinal", "IMA nodes", "Popliteal"],
              "a": 0, "why": "Still gut, still above the pectinate line -> sideways to internal iliac.",
              "img": "/media/<file>"  (optional: copy a picture into data/media first, or use --img-for N <file>)}]}
  "a" = index of the right choice (0 = A). When he finishes, the score lands in data/quiz_results.jsonl, and an
  inbox event ("via": "pad-quiz") arrives if he taps for another round.
"""
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
src = sys.argv[1]
quiz = json.loads(Path(src).read_text(encoding="utf-8") if Path(src).is_file() else src)
args = sys.argv[2:]
while "--img-for" in args:                      # --img-for <item index> <image file>
    i = args.index("--img-for")
    n, f = int(args[i + 1]), Path(args[i + 2])
    dst = DATA / "media" / (hashlib.md5(f.read_bytes()).hexdigest()[:12] + f.suffix.lower())
    dst.parent.mkdir(exist_ok=True)
    shutil.copy(f, dst)
    quiz["items"][n]["img"] = "/media/" + dst.name
    del args[i:i + 3]
if "pairs" in quiz:                              # 🔗 match card: {"type":"match","title":..,"pairs":[["left","right"],...]}
    quiz["type"] = "match"; quiz.setdefault("items", [])
for it in quiz["items"]:
    assert 0 <= it["a"] < len(it["choices"]), it["q"]
quiz["id"] = time.time()
(DATA / "quiz.json").write_text(json.dumps(quiz, ensure_ascii=False), encoding="utf-8")

# 🟨 save it and pin a post-it on the page (tap = load it again later). --no-pin to skip;
# --pin-path/--pin-page/--pin-x/--pin-y to choose where (default: the page he's on now, top-right corner).
def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


import re
slug = re.sub(r"[^a-z0-9]+", "_", (quiz.get("title") or "quiz").lower()).strip("_")[:50] or "quiz"
(DATA / "quizzes").mkdir(exist_ok=True)
(DATA / "quizzes" / (slug + ".json")).write_text(json.dumps(quiz, ensure_ascii=False), encoding="utf-8")
note = opt("--note")                             # 🧠 made from a 📝 note: list it in that note (no extra sticky on the page)
if note:
    nf = DATA / "notes" / Path(note).name
    n = json.loads(nf.read_text(encoding="utf-8"))
    qs = [q for q in n.get("quizzes", []) if q.get("file") != slug + ".json"]
    n["quizzes"] = qs + [{"file": slug + ".json", "title": quiz.get("title") or "Quiz"}]
    nf.write_text(json.dumps(n, ensure_ascii=False), encoding="utf-8")
if "--no-pin" not in args and not note:
    _lj = DATA / "latest.json"   # 12/5: a fresh install has no latest.json yet, so only --pin-path/--pin-page are needed then
    state = json.loads(_lj.read_text()) if _lj.exists() else {"path": None, "page": 1}
    path, page = opt("--pin-path", state["path"]), int(opt("--pin-page", (state.get("star") or {}).get("page", state["page"])))
    if not path: sys.exit("No page to pin to yet: open a PDF on the pad once, or pass --pin-path <file> --pin-page <n> (or --no-pin).")
    mf = DATA / "marks" / (hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16] + ".json")
    marks = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    marks = [m for m in marks if not (m.get("t") == "quiz" and m.get("file") == slug + ".json")]
    label = re.sub(r"^[^A-Za-z0-9]+", "", quiz.get("title") or "Quiz")
    marks.append({"t": "quiz", "file": slug + ".json", "label": label, "x": float(opt("--pin-x", 0.84)), "y": float(opt("--pin-y", 0.02)), "w": 0.14, **({"kind": "match"} if quiz.get("type") == "match" else {})})
    mf.write_text(json.dumps(marks))
print(f"quiz sent: {quiz.get('title')} ({len(quiz.get('pairs') or quiz['items'])} {'pairs' if quiz.get('pairs') else 'questions'})".encode("ascii", "replace").decode())
