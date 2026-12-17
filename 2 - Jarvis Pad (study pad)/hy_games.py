"""🔥 High-yield flags for the NON-question stickies (Alex 2026-10-31: "can you pick stuff like games and Order Ups and matches...
and the label ups, the image occlusion?"). Sets a top-level "hy": true/false in each file, which /api/bookmarks turns into a 🔥 stop.
  - 🎯 Label Hunts (io_*.json): HY if ANY of its labels was picked high-yield for Anki (cvp/week N/<lecture>/build/<prefix> io map.json)
  - 🔢 Order Ups (order_*.json) + 🔗 matches (match_*.json): the cheap model stars the most exam-relevant ~third per lecture (min 1)
  python hy_games.py            (--redo re-picks Order Ups/matches that already have a flag)"""
import glob, json, os, re, sys
from collections import defaultdict
from pathlib import Path

import requests

HERE = Path(__file__).parent; Q = HERE / "data" / "quizzes"
OMS = Path(r"C:\Users\YOU\Desktop\OMS semester 1")
ENV = Path(r"D:\Projects\jarvis-avatar\.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass
MODEL = os.environ.get("HY_MODEL", "deepseek/deepseek-v4-flash")
redo = "--redo" in sys.argv


def setflag(name, hy):
    f = Q / name
    if not f.exists(): return False
    d = json.loads(f.read_text(encoding="utf-8")); d["hy"] = bool(hy)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8"); return True


# 🎯 label hunts from the Anki high-yield picks
n_io = [0, 0]
for mp in glob.glob(str(OMS / "cvp" / "week *" / "*" / "build" / "*io map.json")):
    m = json.loads(Path(mp).read_text(encoding="utf-8"))
    for fname, tapes in (m.get("quizzes") or {}).items():
        hy = any(t.get("hy") for t in tapes.values())
        if setflag(fname, hy): n_io[0] += 1; n_io[1] += hy
print(f"🎯 label hunts: {n_io[1]} of {n_io[0]} high-yield")

# 🔢🔗 Order Ups + matches: one cheap call per lecture
groups = defaultdict(list)
for f in sorted(Q.glob("order_cvp_*.json")) + sorted(Q.glob("match_cvp_*.json")):
    g = re.match(r"(?:order|match)_(cvp_[a-z]+_\d+)_", f.name)
    if g: groups[g.group(1)].append(f)
for slug, files in groups.items():
    docs = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    if not redo and all("hy" in d for d in docs): print(f"{slug}: already flagged"); continue
    lines = []
    for i, (f, d) in enumerate(zip(files, docs)):
        body = d.get("steps") or [p if isinstance(p, str) else " = ".join(map(str, p)) for p in (d.get("pairs") or [])[:6]]
        lines.append(f"{i}: {d.get('title', f.stem)} :: " + " → ".join(map(str, body))[:300])
    k = max(1, round(len(files) / 3))
    prompt = (f"A 1st-year osteopathic med student has these ordering/matching games for one cardiology lecture. Pick the {k} most "
              "HIGH-YIELD ones (most likely tested on the block exam and COMLEX/USMLE Step 1: classic sequences, mechanisms, named "
              f"pathways). Return ONLY JSON: {{\"hy\": [<indexes>]}}\n\n" + "\n".join(lines))
    try:
        r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=120, headers={"Authorization": f"Bearer {KEY}"},
                          json={"model": MODEL, "messages": [{"role": "user", "content": prompt}], "response_format": {"type": "json_object"}})
        r.raise_for_status(); c = r.json()["choices"][0]["message"]["content"]
        pick = {int(x) for x in json.loads(c[c.find("{"):c.rfind("}") + 1]).get("hy", []) if str(x).isdigit() and int(x) < len(files)} or {0}
    except Exception as e:
        print(f"{slug}: model failed ({e}), skipped"); continue
    for i, f in enumerate(files): setflag(f.name, i in pick)
    print(f"🔢 {slug}: {len(pick)} of {len(files)} high-yield: " + ", ".join(docs[i].get("title", files[i].stem) for i in sorted(pick)))
