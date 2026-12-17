"""🧸 Vocab-first quiz per chunk (Alex 2026-10-22: "the first quiz for each chunk should be basic vocabulary... don't repeat vocab").
Sonnet pulls 6-8 key terms + baby definitions from each chunk, in order, never reusing a term from an earlier chunk.
MCQs are built locally (term -> definition, plus 3 reverse questions). Pinned at each chunk start, next to the 🧠 chunk quiz.
  python make_chunk_vocab.py "<pad path under hdm/>" PREFIX "NAME" N_CHUNKS        Claude, 2026-10-22
"""
import json
import random
import re
import subprocess
import sys
from pathlib import Path

import pymupdf
import requests

from add_traps import KEY, MODEL

PAD = Path(__file__).parent
HDM = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
P, PREFIX, NAME, N = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
doc = pymupdf.open(HDM / P)
rnd = random.Random(7)

starts = {}
for i in range(len(doc)):
    for m in re.finditer(rf"Chunk (\d+) of {N}[:\s—-]*([^\n]{{0,70}})", doc[i].get_text()):
        n = int(m.group(1))
        if n not in starts:
            r = doc[i].search_for(m.group(0)[:20])
            starts[n] = (i, m.group(2).strip(), round(r[0].y0 / doc[i].rect.height, 3) if r else 0.05)

PROMPT = """From these study notes (ONE chunk of an immunology lecture), pick the 6-8 most important VOCABULARY terms a 1st-year
DO student must know before tackling concept questions. Give each a baby-simple definition (max 14 words, plain words).
Do NOT use any of these terms already covered in earlier chunks: {used}
Return ONLY JSON: {{"terms": [{{"term": "...", "def": "..."}}]}}

NOTES:
"""


def mcq(q, right, wrong, why=""):
    ch = [right] + list(wrong)
    rnd.shuffle(ch)
    return {"q": q, "choices": ch, "a": ch.index(right), "why": why}


used, marks = [], {}
for n in sorted(starts):
    i0 = starts[n][0]
    i1 = starts[n + 1][0] if n + 1 in starts else len(doc)
    text = "\n".join(doc[i].get_text() for i in range(i0, i1))[:12000]
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=180, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "max_tokens": 2000, "messages": [{"role": "user", "content": PROMPT.format(used=", ".join(used) or "none") + text}],
                                    "response_format": {"type": "json_object"}, "temperature": 0.2})
            txt = r.json()["choices"][0]["message"]["content"]
            terms = json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]["terms"]
            break
        except Exception as e:  # noqa: BLE001
            terms, err = [], e
    low = {u.lower() for u in used}
    pairs = [(t["term"].strip(), t["def"].strip()) for t in terms if t["term"].strip().lower() not in low][:8]
    if len(pairs) < 4:
        print(f"Ch{n}: too few new terms ({len(pairs)}), skipped"); continue
    used += [w for w, _ in pairs]
    items = [mcq(f"<b>{w}</b> =", d, rnd.sample([dd for ww, dd in pairs if ww != w], 3), f"{w}: {d}") for w, d in pairs]
    items += [mcq(f"Which term means: <i>{d}</i>?", w, rnd.sample([ww for ww, dd in pairs if ww != w], 3)) for w, d in rnd.sample(pairs, 3)]
    fn = f"quiz_{PREFIX}_c{n}_vocab.json"
    (PAD / "data/quizzes" / fn).write_text(json.dumps({"title": f"🧸 {NAME} Ch{n} vocab", "items": items}, ensure_ascii=False), encoding="utf-8")
    pg0, title, y = starts[n]
    marks.setdefault(pg0 + 1, []).append({"t": "quiz", "file": fn, "label": f"🧸 Ch{n} vocab (do first)", "x": 0.72, "y": round(min(max(y, 0.02) + 0.06, 0.9), 3), "w": 0.14})
    print(f"Ch{n} p{pg0 + 1}: {len(pairs)} terms: {', '.join(w for w, _ in pairs)}")
# vocab goes first: push the existing 🧠 chunk quiz on that page down a notch
for pg, m in marks.items():
    import hashlib
    mf = PAD / "data/marks" / (hashlib.md5(f"{P}|{pg}".encode()).hexdigest()[:16] + ".json")
    if mf.exists():
        old = json.loads(mf.read_text())
        for k in old:
            if k.get("t") == "quiz" and str(k.get("file", "")).startswith(f"quiz_{PREFIX}_c") and not k["file"].endswith("_vocab.json"):
                k["y"] = round(min(k["y"] + 0.13, 0.92), 3)
        mf.write_text(json.dumps(old))
    subprocess.run([sys.executable, str(PAD / "pad_annotate.py"), "--add", "--path", P, "--page", str(pg), json.dumps(m)], check=True, cwd=PAD, capture_output=True)
print("pinned", len(marks))
