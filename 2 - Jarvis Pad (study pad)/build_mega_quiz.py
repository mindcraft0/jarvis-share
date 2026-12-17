"""💪 One big "everything" quiz for a lecture (Alex 11/8): every pinned quiz + Label Hunt on the lecture, in lecture order,
minus the practice exams. Label Hunt items keep tape+page, so the pad jumps to that slide and glows the tape.
  python build_mega_quiz.py "<pad pdf path>" <pages> "<short name>"  [--pin-page 1]"""
import hashlib, json, os, re, sys
from pathlib import Path
D = Path(__file__).resolve().parent / "data"
rel, npages, name = sys.argv[1], int(sys.argv[2]), sys.argv[3]
pin_page = int(sys.argv[sys.argv.index("--pin-page") + 1]) if "--pin-page" in sys.argv else 1
mk = lambda pg: D / "marks" / (hashlib.md5(f"{rel}|{pg}".encode()).hexdigest()[:16] + ".json")
SKIP = re.compile(r"tbl_test|practice|mega_|intedashboard", re.I)   # InteDashboard = exam-level, do AFTER the mastery deck (Alex 11/8)
items, seen, used = [], set(), []
for pg in range(1, npages + 1):
    f = mk(pg)
    if not f.exists(): continue
    for m in json.load(open(f)):
        if m.get("t") != "quiz" or m.get("kind") not in (None, "io") or SKIP.search(m.get("file", "")): continue
        q = json.load(open(D / "quizzes" / m["file"], encoding="utf-8"))
        src = re.sub(r"^\W+", "", q.get("title") or m.get("label") or m["file"]).strip()
        n = 0
        for it in q.get("items", []):
            if not isinstance(it.get("choices"), list) or not isinstance(it.get("a"), int): continue
            key = (it.get("q", "").strip().lower(), it.get("tape"), it.get("page"))
            if key in seen: continue
            seen.add(key); it = dict(it); it["src"] = f"p{pg} · {src}"
            if q.get("type") == "io": it.setdefault("page", q.get("page", pg))
            items.append(it); n += 1
        used.append((pg, m["file"], n))
slug = "mega_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
title = f"💪 {name}: EVERYTHING ({len(items)} Q)"
(D / "quizzes" / f"{slug}.json").write_text(json.dumps({"title": title, "items": items}, ensure_ascii=False), encoding="utf-8")
f = mk(pin_page); marks = json.load(open(f)) if f.exists() else []
marks = [m for m in marks if m.get("file") != f"{slug}.json"]
marks.append({"t": "quiz", "file": f"{slug}.json", "label": f"💪 {name} EVERYTHING ({len(items)} Q)", "x": 0.74, "y": 0.62, "w": 0.15})
f.write_text(json.dumps(marks))
for u in used: print(*u)
print(f"{len(items)} questions from {len(used)} quizzes -> data/quizzes/{slug}.json, pinned p{pin_page}")
