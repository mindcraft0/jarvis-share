"""🪜 Word-ladder quiz per chunk (Alex 2026-10-22: "I have to do first-order questions first... I don't even know what these words are").
Between the 🧸 vocab quiz and the 🧠 case quiz: for each chunk, Sonnet reads the chunk's CASE questions + vocab and
 1) defines every jargon word the case questions use that the vocab didn't cover (term -> baby meaning MCQs), then
 2) writes 6 simple FIRST-ORDER questions (one fact, one step, no vignette) that build up to the case questions.
Pinned at the chunk start between the vocab and the case quiz.   python make_ladder.py "<pad path>" PREFIX "NAME"   Claude
"""
import hashlib
import json
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from add_traps import KEY, MODEL

PAD = Path(__file__).parent
P, PREFIX, NAME = sys.argv[1], sys.argv[2], sys.argv[3]
rnd = random.Random(3)

PROMPT = """A 1st-year medical student struggles with these case-style questions because he doesn't know many of the words.
Build a "ladder" so he can climb to them.
A) "terms": EVERY technical word/phrase used in the case questions that is NOT already in his vocab list (e.g. serum, in vitro,
   agglutination, anti-human globulin, IgG coating...). Up to 10. Give each a baby-simple meaning (max 14 words).
B) "steps": 6 FIRST-ORDER multiple-choice questions: one fact, one step, NO patient stories, plain wording, 4 choices,
   vary the correct position. They should teach exactly the facts the case questions rely on, easiest first.
Return ONLY JSON: {{"terms": [{{"term": "...", "def": "..."}}], "steps": [{{"q": "...", "choices": ["..","..","..",".."], "a": 0, "why": "one short sentence"}}]}}

HIS VOCAB LIST (already learned): {vocab}

CASE QUESTIONS:
{cases}
"""


def mcq(q, right, wrong, why=""):
    ch = [right] + list(wrong)
    rnd.shuffle(ch)
    return {"q": q, "choices": ch, "a": ch.index(right), "why": why}


def build(n):
    qf = PAD / "data/quizzes" / f"quiz_{PREFIX}_c{n}.json"
    vf = PAD / "data/quizzes" / f"quiz_{PREFIX}_c{n}_vocab.json"
    cases = json.loads(qf.read_text(encoding="utf-8"))["items"]
    vocab = [i["q"].replace("<b>", "").replace("</b> =", "") for i in json.loads(vf.read_text(encoding="utf-8"))["items"] if i["q"].endswith(" =")] if vf.exists() else []
    ctext = "\n".join(f"- {c['q']} | answer: {c['choices'][c['a']]}" for c in cases)
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=240, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT.format(vocab=", ".join(vocab) or "none", cases=ctext)}],
                                    "response_format": {"type": "json_object"}, "temperature": 0.3})
            txt = r.json()["choices"][0]["message"]["content"]
            out = json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]
            break
        except Exception as e:  # noqa: BLE001
            out, err = None, e
    if not out:
        return n, None
    pairs = [(t["term"], t["def"]) for t in out.get("terms", []) if t.get("term") and t.get("def")]
    items = []
    if len(pairs) >= 4:
        items += [mcq(f"🔤 <b>{w}</b> =", d, rnd.sample([dd for ww, dd in pairs if ww != w], 3), f"{w}: {d}") for w, d in pairs]
    items += [s for s in out.get("steps", []) if len(s.get("choices", [])) == 4 and 0 <= s.get("a", -1) < 4]
    return n, items


nums = sorted(int(p.stem.split("_c")[1]) for p in (PAD / "data/quizzes").glob(f"quiz_{PREFIX}_c*.json") if p.stem.split("_c")[1].isdigit())
with ThreadPoolExecutor(9) as ex:
    res = dict(ex.map(build, nums))
for n, items in sorted(res.items()):
    if not items:
        print(f"Ch{n}: failed"); continue
    fn = f"quiz_{PREFIX}_c{n}_ladder.json"
    (PAD / "data/quizzes" / fn).write_text(json.dumps({"title": f"🪜 {NAME} Ch{n} word ladder (before the case quiz)", "items": items}, ensure_ascii=False), encoding="utf-8")
    print(f"Ch{n}: {len(items)} ladder Qs")
    # place it between the vocab (y) and the case quiz (y+0.13 -> push case down another notch)
    for mf in (PAD / "data/marks").glob("*.json"):
        marks = json.loads(mf.read_text())
        v = next((m for m in marks if m.get("file") == f"quiz_{PREFIX}_c{n}_vocab.json"), None)
        if not v or any(m.get("file") == fn for m in marks):
            continue
        for m in marks:
            if m.get("file") == f"quiz_{PREFIX}_c{n}.json":
                m["y"] = round(min(v["y"] + 0.26, 0.92), 3)
        marks.append({"t": "quiz", "file": fn, "label": f"🪜 Ch{n} word ladder (2nd)", "x": v["x"], "y": round(min(v["y"] + 0.13, 0.92), 3), "w": v.get("w", 0.14)})
        mf.write_text(json.dumps(marks))
print("done")
