"""🖼️ Picture Game (Alex 11/9): one sticky that plays the MSK-style red-box game across ALL the high-yield pictures of a
lecture. It bundles every 🎯 Label Hunt (io) deck pinned on the PDF, picture by picture, into one deck
{type:'picgame', items:[{q, choices, a, why, ..., page, tape, box, ans}]} and pins a red "🖼️ Picture Game" sticky.

  python pad_picgame.py "<pad pdf path>" --pin-page 1 --pin-x 0.80 --pin-y 0.58 [--pin-page 46 --pin-x 0.80 --pin-y 0.30 ...]
                        [--name "ILS-5"]   (several --pin-page/--pin-x/--pin-y triples = several stickies, same deck)

The pad already handles Label Hunt items inside a normal quiz (jumps to the slide, glows the tape). pad.html adds the
picture rail, "where your wrong pick really is" crops, per-picture score and visual misses for type 'picgame'.
Re-run after new Label Hunts are made: the deck is rebuilt and the stickies are replaced (not duplicated)."""
import hashlib
import json
import re
import sys
from pathlib import Path

D = Path(__file__).resolve().parent / "data"
args = sys.argv[1:]
if not args or args[0].startswith("--"):
    sys.exit(__doc__)
rel = args[0]
key = lambda pg: hashlib.md5(f"{rel}|{pg}".encode()).hexdigest()[:16] + ".json"
opt = lambda k: [args[i + 1] for i, a in enumerate(args) if a == k]
pins = list(zip(map(int, opt("--pin-page")), map(float, opt("--pin-x")), map(float, opt("--pin-y")))) or [(1, 0.80, 0.58)]
name = (opt("--name") or [re.sub(r"\s*ai slides.*$|\.pdf$", "", Path(rel).stem, flags=re.I).strip() or Path(rel).stem])[0]

# every io deck that belongs to this PDF: pinned on one of its pages, or naming it as its pdf
decks = {}
for qf in D.glob("quizzes/*.json"):
    try: q = json.loads(qf.read_text(encoding="utf-8"))
    except ValueError: continue
    if q.get("type") == "io" and q.get("pdf") == rel and q.get("page"): decks[qf.name] = q
pg = 1
while (D / "ink" / key(pg)).exists() or (D / "marks" / key(pg)).exists() or pg < 3:
    mf = D / "marks" / key(pg)
    if mf.exists():
        for m in json.loads(mf.read_text(encoding="utf-8")):
            if m.get("t") == "quiz" and m.get("kind") == "io" and m.get("file") and m["file"] not in decks:
                qf = D / "quizzes" / m["file"]
                if qf.exists():
                    q = json.loads(qf.read_text(encoding="utf-8")); q.setdefault("page", pg); decks[m["file"]] = q
    pg += 1
    if pg > 400: break

items, pics = [], 0
for fname, q in sorted(decks.items(), key=lambda kv: int(kv[1].get("page", 0))):
    page = int(q["page"]); inkf = D / "ink" / key(page)
    tapes = {s.get("n"): s for s in (json.loads(inkf.read_text(encoding="utf-8")) if inkf.exists() else []) if s.get("t") == "tape" and s.get("box")}
    n0 = len(items)
    for it in q.get("items", []):
        if it.get("tape") is None or not isinstance(it.get("choices"), list) or not isinstance(it.get("a"), int): continue
        t = tapes.get(it["tape"])
        if not t: continue                          # tape gone from the slide: skip (can't glow it)
        it = dict(it); it["page"] = page; it["box"] = t["box"]; it["ans"] = t.get("ans") or it["choices"][it["a"]]
        it["src"] = f"p{page} · picture"
        items.append(it)
    pics += len(items) > n0
if not items:
    sys.exit("No Label Hunt (io) decks with tapes found for that PDF. Make Label Hunts first (make_picture_quizzes.py).")

slug = "picgame_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
title = f"🖼️ {name} Picture Game ({pics} pictures · {len(items)} boxes)"
(D / "quizzes" / f"{slug}.json").write_text(json.dumps({"title": title, "type": "picgame", "pdf": rel, "items": items}, ensure_ascii=False), encoding="utf-8")
for page, x, y in pins:
    mf = D / "marks" / key(page)
    marks = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    marks = [m for m in marks if m.get("file") != f"{slug}.json"]
    marks.append({"t": "quiz", "kind": "picgame", "file": f"{slug}.json", "label": f"all high-yield pics · {pics} pics", "x": x, "y": y, "w": 0.15})
    mf.write_text(json.dumps(marks))
print(f"{title} -> data/quizzes/{slug}.json; pinned on p{', p'.join(str(p[0]) for p in pins)}")
