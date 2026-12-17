"""Alex's ORIGINAL per-chunk kit for AI-slide decks (2026-10-22, "that was the system I liked"):
  🧸 vocab (already made) → 🧠 competency checks (the deck's own check prompts, as MCQs) → ⚡ one-liners note + quiz
  → 📝 the deck's own chunk quiz (answered) → 🏥 application quiz LAST (the case-style quiz_<prefix>_c<n>.json).
Sonnet reads each chunk's text and returns all three; pins go where those sections are in the PDF. Removes 🪜 ladder pins.
  python make_classic_kit.py "<pad path>" PREFIX "NAME" N_CHUNKS        Claude
"""
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
import requests

from add_traps import KEY, MODEL

PAD = Path(__file__).parent
HDM = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
P, PREFIX, NAME, N = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
doc = pymupdf.open(HDM / P)
starts = {}
for i in range(len(doc)):
    for m in re.finditer(rf"Chunk (\d+) of {N}", doc[i].get_text()):
        starts.setdefault(int(m.group(1)), i)
import os
for kv in filter(None, os.environ.get('STARTFIX', '').split(',')):   # e.g. STARTFIX=1:2 (chunk 1 starts at 0-based page 2; skips the roadmap)
    k, v = kv.split(':'); starts[int(k)] = int(v)

PROMPT = """Study notes for ONE chunk of an immunology lecture are below. Build three quizzes FROM THESE NOTES ONLY:
1) "checks": one multiple-choice question for EACH "🧠 Competency check" prompt in the notes (turn the prompt into a clear
   question; first-order, plain words; 4 choices).
2) "oneliners": copy the "⚡ Most high-yield one-liners" list exactly as "ol_text" (list of strings), and write one quick
   MCQ per one-liner as "ol_quiz".
3) "chunk_quiz": the notes' own "📝 Chunk N quiz" questions, kept as written, with 4 choices each and the CORRECT answer
   index (answer them yourself from the notes, carefully).
Every MCQ: {{"q": "...", "choices": ["..","..","..",".."], "a": <0-3>, "why": "one short sentence"}}. Vary the correct position.
Return ONLY JSON: {{"checks": [...], "ol_text": [...], "ol_quiz": [...], "chunk_quiz": [...]}}

NOTES:
"""


def ask(n):
    i0, i1 = starts[n], starts.get(n + 1, len(doc))
    text = "\n".join(doc[i].get_text() for i in range(i0, min(i1 + 1, len(doc))))[:18000]   # +1: a chunk often ends on the page where the next starts
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=300, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "max_tokens": 7000, "messages": [{"role": "user", "content": PROMPT + text}],
                                    "response_format": {"type": "json_object"}, "temperature": 0.2})
            txt = r.json()["choices"][0]["message"]["content"]
            return n, json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]
        except Exception as e:  # noqa: BLE001
            err = e
    print(f"Ch{n} failed: {err}")
    return n, None


def ok(items):
    return [it for it in items or [] if len(it.get("choices", [])) == 4 and 0 <= it.get("a", -1) < 4]


def find(s, lo, hi):
    for i in range(lo, hi):
        r = doc[i].search_for(s)
        if r:
            return i + 1, round(r[0].y0 / doc[i].rect.height, 3)
    return None


with ThreadPoolExecutor(9) as ex:
    import os
    only = [int(x) for x in os.environ.get('ONLY', '').split(',') if x] or sorted(starts)
    res = dict(ex.map(ask, only))
Q, NT = PAD / "data/quizzes", PAD / "data/notes"
add = {}
for n, out in sorted(res.items()):
    if not out:
        continue
    lo, hi = starts[n], min(starts.get(n + 1, len(doc)) + 1, len(doc))
    pg0, y0 = find(f"Chunk {n} of {N}", lo, hi) or (lo + 1, 0.05)
    files = {}
    for kind, items, title in [("checks", ok(out.get("checks")), f"🧠 {NAME} Ch{n} competency checks"),
                               ("olq", ok(out.get("ol_quiz")), f"⚡ {NAME} Ch{n} one-liners quiz"),
                               ("cq", ok(out.get("chunk_quiz")), f"📝 {NAME} Ch{n} chunk quiz")]:
        if items:
            fn = f"quiz_{PREFIX}_c{n}_{kind}.json"
            (Q / fn).write_text(json.dumps({"title": title, "items": items}, ensure_ascii=False), encoding="utf-8")
            files[kind] = (fn, len(items))
    if out.get("ol_text"):
        note = f"{PREFIX}_c{n}_oneliners.json"
        html = "<p>⚡ <b>The must-knows for this chunk.</b></p><ul>" + "".join(f"<li>{x}</li>" for x in out["ol_text"]) + "</ul>"
        (NT / note).write_text(json.dumps({"title": f"⚡ {NAME} Ch{n} one-liners", "html": html}, ensure_ascii=False), encoding="utf-8")
        files["oln"] = (note, len(out["ol_text"]))
    olp = find("Most high-yield one-liners", lo, hi) or (pg0, 0.5)
    cqp = find(f"Chunk {n} quiz", lo, hi) or olp
    if "checks" in files:
        add.setdefault(pg0, []).append({"t": "quiz", "file": files["checks"][0], "label": f"🧠 Ch{n} competency checks (2nd)", "x": 0.72, "y": round(min(y0 + 0.19, 0.9), 3), "w": 0.14})
    if "oln" in files:
        add.setdefault(olp[0], []).append({"t": "note", "file": files["oln"][0], "label": f"⚡ Ch{n} one-liners", "x": 0.72, "y": min(olp[1], 0.9), "w": 0.14})
    if "olq" in files:
        add.setdefault(olp[0], []).append({"t": "quiz", "file": files["olq"][0], "label": f"⚡ Ch{n} one-liners quiz (3rd)", "x": 0.86, "y": min(olp[1], 0.9), "w": 0.12})
    if "cq" in files:
        add.setdefault(cqp[0], []).append({"t": "quiz", "file": files["cq"][0], "label": f"📝 Ch{n} chunk quiz (4th)", "x": 0.72, "y": round(min(cqp[1] + 0.06, 0.9), 3), "w": 0.14})
    print(f"Ch{n}: " + ", ".join(f"{k} {v[1]}" for k, v in files.items()))
# rewrite marks: drop 🪜 ladders, relabel the case quiz as 🏥 application (last), add the new pins
for mf in (PAD / "data/marks").glob("*.json"):
    marks = json.loads(mf.read_text()); changed = False
    keep = []
    for m in marks:
        f = str(m.get("file", ""))
        if f.startswith(f"quiz_{PREFIX}_c") and f.endswith("_ladder.json"):
            changed = True; continue
        if re.fullmatch(rf"quiz_{PREFIX}_c\d+\.json", f):
            m["label"] = "🏥 " + f.split("_c")[1].split(".")[0].join(["Ch", " application (last)"]); m["x"] = 0.86; changed = True
        if f.endswith("_vocab.json") and f.startswith(f"quiz_{PREFIX}_c"):
            m["label"] = m["label"].replace("(do first)", "(1st)"); changed = True
        keep.append(m)
    if changed:
        mf.write_text(json.dumps(keep))
for pg, ms in add.items():
    mf = PAD / "data/marks" / (hashlib.md5(f"{P}|{pg}".encode()).hexdigest()[:16] + ".json")
    marks = json.loads(mf.read_text()) if mf.exists() else []
    have = {m.get("file") for m in marks}
    marks += [m for m in ms if m["file"] not in have]
    mf.write_text(json.dumps(marks))
print("pinned", sum(map(len, add.values())))
