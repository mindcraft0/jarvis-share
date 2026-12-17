"""Add 👶 baby-mode + 🪤 trap explanations to pad quizzes (NotebookLM style).
Each item gets  baby: plain-words why the right answer is right
                traps: list aligned with choices; for each WRONG choice, why someone picks it + why it's wrong (None for the right one)
Uses OpenRouter (key from riko .env, never printed). Skips items that already have 'baby'.  Claude, 2026-10-21.
  python add_traps.py "data/quizzes/quiz_tbl8_*.json"
  🎯 Label Hunt quizzes (type io) are sent ONE item at a time WITH the figure, asked label outlined; --redo-pictures rewrites old blind ones.
"""
import glob
import json, sys
sys.path.insert(0, r'D:\Projects\study-pad')
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ENV = Path("D:/Projects/jarvis-avatar/.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8").splitlines() if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass
import os
# Alex 2026-10-25: Sonnet was 60% of the whole OpenRouter bill. Baby/trap notes only need "good enough":
# cheap open model for text, a cheap model that can SEE for 🎯 picture questions. Override with TRAPS_MODEL / TRAPS_VISION_MODEL.
MODEL = os.environ.get("TRAPS_MODEL", "deepseek/deepseek-v4-flash")
VISION_MODEL = os.environ.get("TRAPS_VISION_MODEL", "openai/gpt-6.1-sol")
HERE = Path(__file__).parent

PROMPT = """You are a medical-school tutor writing feedback for multiple-choice quiz items (1st-year DO student, immunology/histology).
For EACH item return:
- "baby": 1-2 short sentences explaining WHY the correct answer is right, like to a smart 12-year-old, built around an everyday analogy (factory, keys, mail, security guard...). Explain any jargon.
- "traps": an object mapping the index of EACH WRONG choice (as a string) to ONE sentence (max ~30 words) in the form "Tempting because <the real mix-up a student makes, e.g. confusing it with X>, but <why it's wrong>." Name the specific confusion; don't just say it's incorrect.
Be medically accurate. Do not restate the question. Plain text only (no markdown).
Return ONLY a JSON object: {"<item index>": {"answer": "<copy the correct choice text exactly>", "baby": "...", "traps": {"<choice index>": "..."}}, ...}

ITEMS:
"""


def strip(s):
    return re.sub(r"<[^>]+>", "", s)


PIC_NOTE = """THESE QUESTIONS ARE ABOUT THE PICTURE ATTACHED: a lecture figure where each asked label is outlined in CYAN and tagged
"#<item index>" (matching "i" below). Each item asks about ITS tagged label.
Look at the figure. Explain using what is visible: where the structure sits, what it connects to or comes from, what is next to it.
Traps should name look-alike structures in the same figure and how to tell them apart on THIS picture.
The student sees that label covered by a glowing tape, not a cyan box: say "the taped label", never mention cyan or a box.

"""


def figures(quiz, todo):
    """🎯 Label Hunt items -> one jpeg PER FIGURE with every asked label outlined and tagged "#<item index>", so the model
    sees each picture once for all its labels (Alex 2026-10-25: "we're sending the same picture seven times").
    Picture questions need a model that can SEE the picture, or the baby notes are guesses. Returns [(jpeg b64, items)]."""
    import base64
    import hashlib
    import pymupdf
    path, page = quiz["pdf"], quiz["page"]
    ink = HERE / "data" / "ink" / (hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16] + ".json")
    tapes = {t.get("n"): t for t in json.loads(ink.read_text(encoding="utf-8")) if t.get("by") == "jarvis"}
    pg = pymupdf.open(Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm") / path)[page - 1]
    W, H = pg.rect.width, pg.rect.height
    groups = {}
    for i, it in todo:
        t = tapes.get(it.get("tape"))
        if not t:
            continue
        box = pymupdf.Rect(t["box"][0] * W, t["box"][1] * H, t["box"][2] * W, t["box"][3] * H)
        fig = next((pymupdf.Rect(f["bbox"]) for f in pg.get_image_info() if pymupdf.Rect(f["bbox"]).intersects(box)), pg.rect)
        groups.setdefault(tuple(fig), []).append((i, it, box))
    out = []
    for fig, items in groups.items():
        fr = pymupdf.Rect(fig)
        for i, _, box in items:
            pg.draw_rect(box + (-2, -2, 2, 2), color=(0, 0.85, 1), width=2)
            x = box.x1 + 3 if box.x1 + 18 < fr.x1 else box.x0 - 16       # tag on the side that stays inside the picture
            pg.insert_text((x, box.y0 + 8), f"#{i}", fontsize=9, color=(0, 0.45, 0.9))
        z = 1000 / fr.width                                     # ~1000 px wide is plenty to read labels
        out.append((base64.b64encode(pg.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=fr).tobytes("jpeg", jpg_quality=80)).decode(),
                    [(i, it) for i, it, _ in items]))
    return out


def ask(items, img=None):
    body = "\n".join(json.dumps({"i": i, "q": strip(it["q"]), "choices": [strip(c) for c in it["choices"]], "correct": it["a"]}, ensure_ascii=False)
                     for i, it in items)
    content = [{"type": "text", "text": PROMPT.replace("immunology/histology", "medical school") + PIC_NOTE + body},
               {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + img}}] if img else PROMPT + body
    import ai_providers                                  # 🔌 Alex 11/8: job "baby-traps" order (free Gemini keys first) set on /providers
    for _ in range(3):
        try:
            txt = ai_providers.chat([{"role": "user", "content": content}], job="baby-traps", vision=bool(img), json_mode=True,
                                    max_tokens=4000, timeout=180, temperature=0.3)["content"]
            return json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
        except Exception as e:  # noqa: BLE001
            err = e
    print("  failed:", err)
    return {}


def do_file(f):
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    pics = d.get("type") == "io" and d.get("pdf")          # picture questions: one call per FIGURE, all its labels at once
    todo = [(i, it) for i, it in enumerate(d["items"]) if not it.get("baby") or (pics and REDO)]
    n = 0
    if pics:
        try:
            batches = figures(d, todo)
        except Exception as e:  # noqa: BLE001  (missing picture: skip this file, keep going)
            return f"{Path(f).name}: no picture ({e})"
    else:
        batches = [(None, todo[k:k + 10]) for k in range(0, len(todo), 10)]
    for img, chunk in batches:
        out = ask(chunk, img)
        for i, it in chunk:
            o = out.get(str(i)) or {}
            # echo check: the model must copy THIS item's correct answer, else its feedback may belong to another item
            if not o.get("baby") or strip(o.get("answer", "")).strip().lower() != strip(it["choices"][it["a"]]).strip().lower():
                continue
            it["baby"] = o["baby"].strip()
            tr = o.get("traps") or {}
            traps = [None if k == it["a"] else (tr.get(str(k)) or "").strip() or None for k in range(len(it["choices"]))]
            if sum(t is None for t in traps) != 1:
                continue
            it["traps"] = traps
            n += 1
    Path(f).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return f"{Path(f).name}: +{n}/{len(todo)}"


REDO = "--redo-pictures" in sys.argv                       # rewrite Label Hunt notes that were made without seeing the picture

if __name__ == "__main__":
    files = sorted({p for a in sys.argv[1:] if not a.startswith("--") for p in glob.glob(str(HERE / a) if not Path(a).is_absolute() else a)})
    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(do_file, files):
            print(line)
