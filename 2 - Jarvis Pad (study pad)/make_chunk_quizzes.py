"""One combined, no-repeat quiz per chunk, written by Sonnet (OpenRouter) straight from an AI-slides PDF's chunk text.
For decks that came without pad quizzes (e.g. TBL-10 Part 2). Pins each quiz at its chunk start. Claude, 2026-10-22.
  python make_chunk_quizzes.py "<pad path under hdm/>" PREFIX "NAME" N_CHUNKS
"""
import hashlib
import json
import re
import subprocess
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
    for m in re.finditer(rf"Chunk (\d+) of {N}[:\s—-]*([^\n]{{0,70}})", doc[i].get_text()):
        n = int(m.group(1))
        if n not in starts:
            r = doc[i].search_for(m.group(0)[:20])
            starts[n] = (i, m.group(2).strip(), round(r[0].y0 / doc[i].rect.height, 3) if r else 0.05)

PROMPT = """You write exam-style multiple-choice questions for a 1st-year DO student (immunology), from ONE chunk of study notes.
Write 8 questions that cover the chunk's DIFFERENT testable facts. Each fact is tested ONCE (no two questions on the same fact).
Mix: ~3 short clinical vignettes, ~3 mechanism/compare questions, ~2 quick recall. 4 choices each, plausible distractors,
vary the correct position. Be medically accurate and stick to what the notes teach.
Return ONLY JSON: {"items": [{"q": "...", "choices": ["..","..","..",".."], "a": <0-3>, "why": "one short sentence"}]}

NOTES:
"""


def make(n):
    i0 = starts[n][0]
    i1 = starts[n + 1][0] if n + 1 in starts else len(doc)
    text = "\n".join(doc[i].get_text() for i in range(i0, i1))[:14000]
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=240, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT + text}],
                                    "response_format": {"type": "json_object"}, "temperature": 0.3})
            txt = r.json()["choices"][0]["message"]["content"]
            items = json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]["items"]
            items = [it for it in items if len(it["choices"]) == 4 and 0 <= it["a"] < 4]
            if items:
                return n, items
        except Exception as e:  # noqa: BLE001
            err = e
    raise SystemExit(f"chunk {n} failed: {err}")


with ThreadPoolExecutor(9) as ex:
    results = dict(ex.map(make, sorted(starts)))
marks = {}
for n, items in sorted(results.items()):
    pg0, title, y = starts[n]
    fn = f"quiz_{PREFIX}_c{n}.json"
    (PAD / "data/quizzes" / fn).write_text(json.dumps({"title": f"🧠 {NAME} Ch{n}: {title}", "items": items}, ensure_ascii=False), encoding="utf-8")
    marks.setdefault(pg0 + 1, []).append({"t": "quiz", "file": fn, "label": f"🧠 Ch{n} quiz", "x": 0.72, "y": round(min(max(y, 0.02) + 0.06, 0.9), 3), "w": 0.14})
    print(f"Ch{n} p{pg0 + 1}: {len(items)} Qs  {title}")
for pg, m in sorted(marks.items()):
    subprocess.run([sys.executable, str(PAD / "pad_annotate.py"), "--add", "--path", P, "--page", str(pg), json.dumps(m)], check=True, cwd=PAD, capture_output=True)
print("pinned", sum(map(len, marks.values())))
