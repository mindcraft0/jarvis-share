"""🔥 Star the HIGH-YIELD questions in pad quizzes (Alex 2026-10-29: "I have a hard time picking what's high-yield... a high-yield
mode where the next arrow only goes to high-yield stuff"). Adds "hy": true to the items worth doing on a fast pass; the pad's
🔥 mode then asks only those (vocab + one-liner quizzes count as all-HY and are not sent). Cheap model, one call per quiz file.
  python tag_hy.py "data/quizzes/quiz_cvp_tbl_2_*.json"        (--redo re-tags files that already have stars)"""
import glob
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HERE = Path(__file__).parent
ENV = Path(r"D:\Projects\jarvis-avatar\.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8", errors="replace").splitlines()
           if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass
MODEL = os.environ.get("HY_MODEL", "deepseek/deepseek-v4-flash")

PROMPT = """You are helping a 1st-year osteopathic medical student (my school, cardiopulmonary block) decide which quiz questions are HIGH-YIELD,
i.e. most likely to be tested on the block exam and COMLEX/USMLE Step 1: classic buzzwords and associations, "most common" facts,
core definitions a learning objective would ask, key mechanisms, and named defects/syndromes with their tell-tale clues.
NOT high-yield: trivia, numbers nobody tests, textbook/edition details, minor wording variations of a fact already starred.
Star roughly 30-45% of the items (at least 1). Return ONLY JSON: {"hy": [<item indexes>], "why": "<one short line>"}

ITEMS (index: question → correct answer):
"""


def strip(s):
    return re.sub(r"<[^>]+>", "", str(s or "")).strip()


def tag(path, redo):
    f = Path(path); q = json.loads(f.read_text(encoding="utf-8"))
    if re.search(r"_(vocab|olq)\.json$", f.name) or q.get("type") in ("match", "io") or f.name.startswith(("io_", "order_", "match_")):
        return f"{f.name}: skipped (all high-yield or not a question quiz)"
    items = q.get("items") or []
    if not items: return f"{f.name}: no items"
    if any("hy" in it for it in items) and not redo: return f"{f.name}: already tagged"
    lines = "\n".join(f"{i}: {strip(it.get('q'))[:300]} → {strip(it['choices'][it['a']])[:120]}" for i, it in enumerate(items))
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=120,
                      headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT + lines}], "response_format": {"type": "json_object"}})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"]
    hy = {int(x) for x in json.loads(txt[txt.find("{"):txt.rfind("}") + 1]).get("hy", []) if str(x).isdigit() and int(x) < len(items)}
    if not hy: hy = {0}
    for i, it in enumerate(items): it["hy"] = i in hy
    f.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"{f.name}: 🔥 {len(hy)}/{len(items)}"


if __name__ == "__main__":
    redo = "--redo" in sys.argv
    files = sorted({p for a in sys.argv[1:] if not a.startswith("--") for p in glob.glob(str(HERE / a) if not os.path.isabs(a) else a)})
    with ThreadPoolExecutor(6) as ex:
        for line in ex.map(lambda p: tag(p, redo), files):
            print(line)
