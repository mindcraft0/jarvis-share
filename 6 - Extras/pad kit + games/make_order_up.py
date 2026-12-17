"""🔢 Order Up! stickies for Jarvis Pad (Alex 2026-10-27: "the sequence games are so freaking helpful, make it its own sticky").  Claude

Finds every little sequence in a lecture (pathways, timelines, "first this, then that" chains of 3+ steps) and pins a teal
🔢 Order Up! sticky next to each one. Tapping it opens the shared drag-to-order game (hdm/week 3/General/Games/Order Up.html)
with instant feedback; a first-try perfect run stars the sticky (✨ shiny bookmark, counts toward the chunk's gold).
One cheap AI call per lecture (DeepSeek flash) reads build/<prefix>.md; re-running replaces this lecture's Order Up stickies.

  python make_order_up.py "<lecture folder>" "<prefix e.g. cvp tbl 3>" [--also="<other pad path of the same PDF>"]
Data: D:/Projects/study-pad/data/quizzes/order_<prefix>_<slug>.json = {type:'order', title, prompt, steps}
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf
import requests

from oneshot_openrouter import KEY

MODEL = "deepseek/deepseek-v4-flash"
PAD = Path(r"D:\Projects\study-pad")
HDM = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
LINK = "CVP (cardio)"                                    # junction inside hdm/ -> ../cvp

ASK = """Below is a lecture study guide. Find every SEQUENCE worth drilling as a drag-into-order game: a pathway, flow of blood,
developmental timeline, cascade, cause-and-effect chain, or numbered list of steps, with 3 to 9 steps whose ORDER matters.
Skip mappings (A -> B pairs), lists where order is arbitrary, and the answer keys / practice-question sections.
Return ONLY a JSON list, best first, at most 15 items:
[{"title": "fun title, max 4 words", "prompt": "one short instruction, e.g. Follow blood from inflow to outflow.",
  "anchor": "an EXACT phrase of 2-6 words copied verbatim from the guide right where this sequence appears",
  "steps": ["short step 1", "short step 2", ...]}]
Steps: max 7 words each, in the correct order, faithful to the guide. NEVER put numbers, phase numbers, letters
or words like "first/then/finally" in a step that would give the order away (write "Rapid Na+ upstroke", not "Phase 0: Na+ upstroke").

GUIDE:
"""


def ask_ai(md):
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=300,
                      headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": MODEL, "messages": [{"role": "user", "content": ASK + md}], "temperature": 0.2})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"].get("content") or ""
    return json.loads(txt[txt.index("["):txt.rindex("]") + 1])


GIVEAWAY = re.compile(r"^\s*(?:(?:phase|step|stage)\s*\d+[a-z]?\s*[:.)\-–]|\d+\s*[:.)]|[a-z][:.)])\s+", re.I)   # not "L-type"


def clean(steps):
    """Belt and braces: strip "Phase 0:", "Step 2.", "3)" prefixes the model sometimes leaves in (they give the order away)."""
    return [GIVEAWAY.sub("", st).strip() for st in steps]


def key(path, page):
    return hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16]


def main(folder, prefix, also=None):
    folder = Path(folder).resolve()
    md = (folder / "build" / f"{prefix}.md").read_text(encoding="utf-8")
    pdf = next(folder.glob("*ai slides (one-shot*.pdf"))
    pads = [f"{LINK}/{pdf.relative_to(folder.parents[1]).as_posix()}"] + ([also] if also else [])
    doc = pymupdf.open(pdf)
    slug_pre = re.sub(r"[^a-z0-9]+", "_", prefix.lower()).strip("_")
    for attempt in range(3):                             # the cheap model sometimes returns nothing: try again
        try:
            seqs = ask_ai(md)
            break
        except (ValueError, KeyError, requests.RequestException) as e:
            print("  AI reply unusable, retrying:", e)
    else:
        sys.exit("no usable AI reply after 3 tries; old stickies left as they were")
    seqs = [dict(s, steps=clean(s["steps"])) for s in seqs if 3 <= len(s.get("steps", [])) <= 9]

    for pad in pads:                                     # clear this lecture's old Order Up stickies
        for pg in range(1, doc.page_count + 1):
            f = PAD / "data" / "marks" / (key(pad, pg) + ".json")
            if f.exists():
                ms = json.loads(f.read_text(encoding="utf-8"))
                keep = [m for m in ms if not (m.get("kind") == "order" and str(m.get("file", "")).startswith(f"order_{slug_pre}_"))]
                if len(keep) != len(ms):
                    f.write_text(json.dumps(keep, ensure_ascii=False), encoding="utf-8")

    placed = 0
    for s in seqs:
        hit = None
        for pno in range(doc.page_count):
            rs = doc[pno].search_for(s["anchor"])
            if rs:
                hit = (pno + 1, rs[0].y0 / doc[pno].rect.height)
                break
        if not hit:
            print("  no page for:", s["title"], "| anchor:", s["anchor"])
            continue
        name = f"order_{slug_pre}_{re.sub(r'[^a-z0-9]+', '_', s['title'].lower()).strip('_')}.json"
        (PAD / "data" / "quizzes" / name).write_text(json.dumps(
            {"type": "order", "title": s["title"], "prompt": s.get("prompt", ""), "steps": s["steps"]}, ensure_ascii=False), encoding="utf-8")
        page, y = hit
        for pad in pads:
            f = PAD / "data" / "marks" / (key(pad, page) + ".json")
            ms = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
            ms.append({"t": "game", "kind": "order", "file": name, "label": s["title"],
                       "x": 0.74, "y": round(max(0.02, min(0.9, y - 0.02)), 3), "w": 0.16})
            f.write_text(json.dumps(ms, ensure_ascii=False), encoding="utf-8")
        placed += 1
        print(f"  p{page}  🔢 {s['title']} ({len(s['steps'])} steps)")
    print(f"🔢 {placed} Order Up stickies on {', '.join(p.split('/')[-1] for p in pads)}")
    import subprocess                                    # 💡 one-line "why" per step (tap a placed step in the game)
    subprocess.run([sys.executable, str(PAD / "add_order_whys.py"), f"data/quizzes/order_{slug_pre}_*.json"], cwd=PAD)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    also = next((x.split("=", 1)[1] for x in sys.argv if x.startswith("--also=")), None)
    main(a[0], a[1], also)
