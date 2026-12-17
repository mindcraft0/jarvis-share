"""Remove repeat questions across one chunk's quizzes (Alex 2026-10-22: "I feel like I've taken the same quiz four times").
For each chunk: vocab + one-liners + competency checks + chunk quiz go to Sonnet (OpenRouter), which lists questions that
test the SAME fact as a higher-priority one. Priority kept: chunk quiz (never touched) > checks > one-liners > vocab.
Everything that survives from checks/one-liners/vocab is merged into ONE "🧠 extras (no repeats)" quiz (the _checks file);
the separate 🧸 vocab and ⚡ one-liner quiz pins are removed (notes stay). Originals + marks backed up in data/quiz_bak_dedupe/.
Claude, 2026-10-22.     python dedupe_quizzes.py tbl8 4 5 6 7 8 9 10
"""
import glob
import json
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from add_traps import KEY, MODEL

DATA = Path(__file__).parent / "data"
Q, BAK = DATA / "quizzes", DATA / "quiz_bak_dedupe"
KINDS = [("quiz", ""), ("checks", "_checks"), ("oneliners", "_oneliners"), ("vocab", "_vocab")]   # priority order

PROMPT = """Below are multiple-choice questions from 4 quizzes on ONE lecture chunk. A student is short on time and keeps
seeing the same fact tested again. Find the questions that are REDUNDANT: they test the same fact/concept as another
question that is higher priority. Priority: quiz > checks > oneliners > vocab (never drop a 'quiz' item). Within the same
quiz type, keep the harder/more applied one. Only drop true repeats (same fact), not merely related topics.
Return ONLY one JSON object: {"drop": ["<id>", ...]}

QUESTIONS (id | question | correct answer):
"""


def strip(s):
    return re.sub(r"<[^>]+>", "", s)


def ask(lines):
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=180, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT + "\n".join(lines)}],
                                    "response_format": {"type": "json_object"}, "temperature": 0})
            txt = r.json()["choices"][0]["message"]["content"]
            return json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]
        except Exception as e:  # noqa: BLE001
            err = e
    raise err


def chunk(pre, n):
    files = {k: Q / f"quiz_{pre}_c{n}{suf}.json" for k, suf in KINDS}
    data = {k: json.loads(f.read_text(encoding="utf-8")) for k, f in files.items() if f.exists()}
    lines = [f"{k}:{i} | {strip(it['q'])} | {strip(it['choices'][it['a']])}" for k, d in data.items() for i, it in enumerate(d["items"])]
    drop = {d for d in ask(lines).get("drop", []) if re.fullmatch(r"(checks|oneliners|vocab):\d+", d)}
    BAK.mkdir(exist_ok=True)
    (BAK / f"drops_{pre}_c{n}.json").write_text(json.dumps(sorted(drop)))
    extras = []
    for k in ("checks", "oneliners", "vocab"):
        if k in data:
            if not (BAK / files[k].name).exists():
                shutil.copy(files[k], BAK / files[k].name)
            extras += [it for i, it in enumerate(data[k]["items"]) if f"{k}:{i}" not in drop]
    gone = [files["oneliners"].name, files["vocab"].name]
    if extras:
        (Q / files["checks"].name).write_text(json.dumps({"title": f"🧠 {pre.upper().replace('TBL', 'TBL-')} Ch{n} extras (no repeats)",
                                                          "items": extras}, ensure_ascii=False), encoding="utf-8")
    else:
        gone.append(files["checks"].name)
    for mf in glob.glob(str(DATA / "marks" / "*.json")):            # unpin the quizzes that are now merged/empty
        marks = json.loads(Path(mf).read_text())
        keep = [m for m in marks if not (m.get("t") == "quiz" and m.get("file") in gone)]
        if len(keep) != len(marks):
            if not (BAK / ("marks_" + Path(mf).name)).exists():
                shutil.copy(mf, BAK / ("marks_" + Path(mf).name))
            for m in keep:
                if m.get("t") == "quiz" and m.get("file") == files["checks"].name:
                    m["label"] = f"🧠 Ch{n} extras"
            Path(mf).write_text(json.dumps(keep))                    # ASCII (pad_annotate reads cp1252)
    total = sum(len(d["items"]) for d in data.values())
    return f"Ch{n}: {total} -> {len(data['quiz']['items']) + len(extras)} questions ({len(drop)} repeats removed)"


if __name__ == "__main__":
    pre, nums = sys.argv[1], [int(x) for x in sys.argv[2:]]
    for n in nums:                                                   # sequential: marks files are shared
        print(chunk(pre, n), flush=True)
