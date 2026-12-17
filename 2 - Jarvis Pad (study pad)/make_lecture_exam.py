"""🧪 20-Q practice exam for ANY lecture (same prompt + model as make_tbl_tests.py, job "practice-exam" = GPT-6.1 Sol).
  python make_lecture_exam.py "<lesson .md>" "<pad pdf path>" <pin page> "<short name>" [--open] [--x .74 --y .4]"""
import hashlib, json, re, sys, time
from pathlib import Path
sys.path.insert(0, r"C:\Users\YOU\Desktop\OMS semester 1\cvp\general"); sys.path.insert(0, r"D:\Projects\study-pad")
import make_tbl_tests as T, ai_providers
PAD = Path(r"D:\Projects\study-pad\data")
md, rel, page, name = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
opt = lambda k, d: float(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
t = Path(md).read_text(encoding="utf-8")
t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t); t = re.sub(r"<svg.*?</svg>", "", t, flags=re.S); t = re.sub(r"<[^>]+>", "", t)
t = re.sub(r"\n\s*\n+", "\n", t)[:60000]
if "--b" in sys.argv:   # version B = Gemini 4 Argon (Alex 11/8: alternate models so retakes get fresh questions)
    pv = next(x for x in ai_providers.load()["providers"] if x["id"] == "openrouter")
    c0, _u = ai_providers._call(pv, [{"role": "user", "content": T.PROMPT + t}], "google/gemini-4-argon", True, 16000, 600, None)
    rr = {"content": c0, "model": "google/gemini-4-argon"}; name = name + " B"
else:
    rr = ai_providers.chat([{"role": "user", "content": T.PROMPT + t}], job="practice-exam", json_mode=True, max_tokens=16000, timeout=600)
c = rr["content"]
items = [it for it in json.loads(c[c.find("{"):c.rfind("}") + 1])["items"] if isinstance(it.get("a"), int) and len(it.get("choices", [])) == 5 and 0 <= it["a"] < 5][:20]
slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + "_practice_exam_20_q"
title = f"🧪 {name} practice exam ({len(items)} Q)"
q = {"title": title, "items": items}
(PAD / "quizzes" / f"{slug}.json").write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
mf = PAD / "marks" / (hashlib.md5(f"{rel}|{page}".encode()).hexdigest()[:16] + ".json")
marks = json.loads(mf.read_text()) if mf.exists() else []
marks = [m for m in marks if m.get("file") != f"{slug}.json"]
marks.append({"t": "quiz", "file": f"{slug}.json", "label": f"{name} practice exam (20 Q)", "x": opt("--x", 0.74), "y": opt("--y", 0.4), "w": 0.15})
mf.write_text(json.dumps(marks))
if "--open" in sys.argv:
    q["id"] = time.time(); (PAD / "quiz.json").write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
print(f"{len(items)} Q by {rr['model']} -> {slug}.json, pinned p{page}")
