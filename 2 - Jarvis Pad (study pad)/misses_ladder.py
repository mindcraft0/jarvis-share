"""🪜 Misses Ladder (Alex 2026-10-30: "baby mode level 0 questions for the stuff I miss, then higher and higher levels... organised").
Every question he missed / said "I don't know" / guessed (confidence ≤ 2) on the FIRST try in a lecture's pad quizzes becomes 4 levels:
  L0 👶 baby: one-line plain explanation + an easy question     L1 🔁 the original question again
  L2 🔀 same idea asked a new way (apply it)                     L3 🩺 short exam-style clinical vignette
Writes data/quizzes/quiz_<slug>_ladder_L0..L3.json + a 🪜 note (data/notes/<slug>_ladder.json) listing the misses by chunk with the
baby line, and pins the note on page 1 of the lecture's pad PDF(s). Cheap model, a few cents.
  python misses_ladder.py "<pad path substring, e.g. TBL-3 ai slides>" <slug e.g. cvp_tbl_3> "<short name e.g. TBL-3>" [--since 2026-10-29] [--pin "<pad path>"]...
"""
import glob, hashlib, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HERE = Path(__file__).parent; DATA = HERE / "data"
ENV = Path(r"D:\Projects\jarvis-avatar\.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass
MODEL = os.environ.get("LADDER_MODEL", "deepseek/deepseek-v4-flash")

PROMPT = """You write study questions for a 1st-year osteopathic medical student (cardiopulmonary block). He MISSED the question below.
Make three new multiple-choice items about the SAME core idea, each with 4 choices and exactly one correct answer:
- "L0": baby level. First a one-sentence plain-words explanation with an everyday analogy ("baby"), then a very easy question that the explanation basically answers.
- "L2": the same idea asked a different way, so he must APPLY it (not just recall the same wording).
- "L3": a short USMLE/COMLEX-style clinical vignette (2-3 sentences) that tests the idea.
Each item: {"q": "...", "choices": ["...","...","...","..."], "a": <index of correct choice>, "why": "<1-2 sentences why it's right>"}.
Also give "concept": a 3-7 word name for the idea. Be medically accurate. Plain text (no markdown). Return ONLY JSON:
{"concept": "...", "baby": "...", "L0": {...}, "L2": {...}, "L3": {...}}

MISSED QUESTION: """


def strip(s): return re.sub(r"<[^>]+>", "", str(s or "")).strip()


def misses(path_part, since):
    by_title = {}
    for f in glob.glob(str(DATA / "quizzes" / "*.json")):
        try: q = json.loads(Path(f).read_text(encoding="utf-8"))
        except ValueError: continue
        if q.get("title"): by_title.setdefault(q["title"], (Path(f).name, q))
    out = {}
    for line in (DATA / "quiz_results.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        r = json.loads(line)
        if path_part not in (r.get("path") or "") or (r.get("ts") or "") < since or r.get("title") not in by_title: continue
        fname, q = by_title[r["title"]]
        if q.get("type") in ("io", "match") or not q.get("items"): continue
        seen = set()
        for a in r.get("answers", []):
            i = a.get("i")
            if i in seen or i is None or i >= len(q["items"]): continue
            seen.add(i)
            if (not a.get("ok")) or a.get("idk") or (a.get("ok") and 0 < (a.get("conf") or 3) <= 2):
                ch = re.search(r"Ch(\d+)", r["title"]); out[(fname, i)] = (int(ch.group(1)) if ch else 99, q["items"][i], r["title"])
    return out


def gen(item):
    it = item[1]
    txt = f"{strip(it.get('q'))}\nChoices: " + " | ".join(strip(c) for c in it["choices"]) + f"\nCorrect: {strip(it['choices'][it['a']])}\nWhy: {strip(it.get('why'))[:400]}"
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=120, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT + txt}], "response_format": {"type": "json_object"}})
            r.raise_for_status(); c = r.json()["choices"][0]["message"]["content"]
            d = json.loads(c[c.find("{"):c.rfind("}") + 1])
            if all(isinstance(d.get(k), dict) and len(d[k].get("choices", [])) == 4 and isinstance(d[k].get("a"), int) for k in ("L0", "L2", "L3")): return d
        except Exception:
            pass
    return None


def pin(padpath, note_file, label):
    mf = DATA / "marks" / (hashlib.md5(f"{padpath}|1".encode()).hexdigest()[:16] + ".json")
    marks = json.loads(mf.read_text()) if mf.exists() else []
    marks = [m for m in marks if m.get("file") != note_file]
    marks.append({"t": "note", "file": note_file, "label": label, "x": 0.03, "y": 0.04})
    mf.write_text(json.dumps(marks))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:]]
    part, slug, name = a[0], a[1], a[2]
    since = a[a.index("--since") + 1] if "--since" in a else "0000"
    pins = [a[k + 1] for k, x in enumerate(a) if x == "--pin"]
    ms = misses(part, since)
    keys = sorted(ms, key=lambda k: (ms[k][0], k))
    print(len(keys), "misses")
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(gen, [ms[k] for k in keys]))
    levels = {"L0": [], "L1": [], "L2": [], "L3": []}; rows = {}
    for k, d in zip(keys, res):
        ch, orig, title = ms[k]
        if not d: continue
        l0 = {**d["L0"], "baby": d.get("baby", ""), "hy": True}
        if l0["baby"]: l0["q"] = "👶 <i>" + l0["baby"] + "</i><br><br>" + l0["q"]   # Level 0: read the baby line FIRST
        levels["L0"].append(l0)
        levels["L1"].append({**orig, "hy": True})
        levels["L2"].append({**d["L2"], "hy": True}); levels["L3"].append({**d["L3"], "hy": True})
        rows.setdefault(ch, []).append((d.get("concept", ""), d.get("baby", "")))
    names = {"L0": "👶 Level 0: baby mode", "L1": "🔁 Level 1: the original questions", "L2": "🔀 Level 2: asked a new way", "L3": "🩺 Level 3: exam-style cases"}
    quizzes = []
    for L, items in levels.items():
        f = f"quiz_{slug}_ladder_{L}.json"; t = f"🪜 {name} misses · {names[L]}"
        (DATA / "quizzes" / f).write_text(json.dumps({"title": t, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
        quizzes.append({"file": f, "title": t})
    html = (f"<p><b>🪜 Your {name} Misses Ladder</b>: the {sum(map(len, rows.values()))} questions you missed, guessed or said "
            "“I don't know” on the first try. Climb in order: <b>Level 0 → 1 → 2 → 3</b>. Finish a level (⚡ Skim works great), "
            "use <b>🔁 Redo my misses</b> until it's clean, then go up. If a level feels shaky, drop back one.</p>")
    for ch in sorted(rows):
        html += f"<h4>Chunk {ch if ch != 99 else '?'}</h4><ul>" + "".join(f"<li><b>{c}</b>: {b}</li>" for c, b in rows[ch]) + "</ul>"
    note = f"{slug}_ladder.json"
    (DATA / "notes" / note).write_text(json.dumps({"title": f"🪜 {name} Misses Ladder", "html": html, "quizzes": quizzes}, ensure_ascii=False), encoding="utf-8")
    for p in pins: pin(p, note, f"🪜 {name} Misses Ladder")
    print("built", {L: len(v) for L, v in levels.items()}, "note", note, "pinned on", len(pins))
