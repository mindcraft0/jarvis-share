"""Exam-wide "lecture-only facts vs repeat themes" sheet (Alex 2026-10-22). Claude.
Stage 1: Sonnet lists ~18 high-yield testable facts per lecture (from the AI-slide decks).
Stage 2: Sonnet compares all lists -> facts unique to ONE lecture vs themes that recur across lectures.
Output: pad note data/notes/exam_unique_facts.json (+ an .html copy in hdm/general).
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
import requests

from add_traps import KEY, MODEL

HDM = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
DECKS = {
    "TBL-7": "week 3/1 Monday/TBL-7/tbl 7 ai slides (dark, with writing space).pdf",
    "DSA-4": "week 3/2 Tuesday/DSA-4/dsa 4 ai slides (dark, with writing space).pdf",
    "TBL-8": "week 3/3 Wednesday/TBL-8/tbl 8 ai slides (dark, with writing space).pdf",
    "DSA-5": "week 3/4 Thursday/DSA-5/dsa 5 ai slides (dark, with writing space).pdf",
    "TBL-9": "week 3/5 Friday/TBL-9/tbl 9 ai slides (dark, with writing space).pdf",
    "TBL-10 P1": "week 4/1 Monday/TBL-10/tbl 10 part 1 ai slides (dark, with writing space).pdf",
    "TBL-10 P2": "week 4/1 Monday/TBL-10/tbl 10 part 2 ai slides (dark, with writing space).pdf",
    "TBL-11": "week 4/2 Tuesday/TBL-11/tbl 11 lean notes (dark, with writing space).pdf",
    "TBL-12": "week 4/3 Wednesday/TBL-12/tbl 12 ai slides (one-shot, dark, with writing space).pdf",
    "DSA-6": "week 4/4 Thursday/DSA-6/dsa 6 ai slides (one-shot, dark, with writing space).pdf",
}


def chat(prompt, maxtok=6000):
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=300, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "max_tokens": maxtok, "messages": [{"role": "user", "content": prompt}],
                                    "response_format": {"type": "json_object"}, "temperature": 0.2})
            txt = r.json()["choices"][0]["message"]["content"]
            return json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]
        except Exception as e:  # noqa: BLE001
            err = e
    raise SystemExit(err)


def facts(item):
    name, rel = item
    p = HDM / rel
    if not p.exists():
        return name, []
    text = "\n".join(pg.get_text() for pg in pymupdf.open(p))[:90000]
    out = chat(f"""These are study notes for ONE medical-school immunology lecture ({name}). List the 18 most high-yield, exam-testable
facts as short one-liners (max 18 words each), concrete (molecules, cells, diseases, labs, mechanisms). Return ONLY JSON: {{"facts": ["..."]}}

NOTES:
{text}""")
    return name, out.get("facts", [])


RAW1 = Path(__file__).parent / "data/exam_facts_stage1.json"
if RAW1.exists():
    per = json.loads(RAW1.read_text(encoding="utf-8"))
else:
    with ThreadPoolExecutor(10) as ex:
        per = dict(ex.map(facts, DECKS.items()))
    RAW1.write_text(json.dumps(per, ensure_ascii=False), encoding="utf-8")
for k, v in per.items():
    print(k, len(v))
blob = "\n".join(f"## {k}\n" + "\n".join(f"- {f}" for f in v) for k, v in per.items())
res = chat(f"""Below are high-yield facts from each lecture of a medical immunology exam. Sort them:
1. "unique": for EACH lecture, the facts that appear ONLY in that lecture (no other lecture covers that fact). Keep them short (max 15 words), 5-9 per lecture.
2. "repeat": 8-12 THEMES that come up in 2+ lectures, each with the lectures it appears in.
Return ONLY JSON: {{"unique": {{"<lecture>": ["fact", ...]}}, "repeat": [{{"theme": "...", "lectures": ["TBL-8", ...]}}]}}

{blob}""", maxtok=16000)
html = "<p>🔎 <b>Lecture-only facts</b> are the easiest to forget, because you only saw them once. <b>Repeat themes</b> are high-yield too, and you've already seen them many times.</p>"
for lec, fs in res.get("unique", {}).items():
    html += f"<p>📘 <b>{lec}: only here</b></p><ul>" + "".join(f"<li>{f}</li>" for f in fs) + "</ul>"
html += "<p>🔁 <b>Repeat themes (show up in several lectures)</b></p><ul>" + "".join(
    f"<li>{t['theme']} <i>({', '.join(t['lectures'])})</i></li>" for t in res.get("repeat", [])) + "</ul>"
note = {"title": "🔎 Exam: lecture-only facts vs repeat themes", "html": html}
pad = Path(__file__).parent
(pad / "data/notes/exam_unique_facts.json").write_text(json.dumps(note, ensure_ascii=False), encoding="utf-8")
(HDM / "general/exam unique facts (2026-10-22).html").write_text(f"<meta charset='utf-8'><h2>{note['title']}</h2>{html}", encoding="utf-8")
(pad / "data/exam_facts_raw.json").write_text(json.dumps({"per": per, "res": res}, ensure_ascii=False, indent=1), encoding="utf-8")
print("unique lectures:", list(res.get("unique", {})), "repeat themes:", len(res.get("repeat", [])))
