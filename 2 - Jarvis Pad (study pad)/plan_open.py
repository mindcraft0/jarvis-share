"""📅 Open TBL n's 20-Q practice exam on the pad: jump to the lecture's last page (where its 🧪 sticky is) and pop the quiz open.
Alex 11/8: alternate GPT (A) and Gemini 4 Argon (B) versions, so a retake gives FRESH questions: whichever version he has
taken fewer times today opens (A first).
  python plan_open.py 3          python plan_open.py 3 b   (force a version)
"""
import json, re, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent; DATA = HERE / "data"
n = sys.argv[1]
t = json.loads((DATA / "tbl_tests.json").read_text())[n]

def taken(version):
    day = time.strftime("%Y-%m-%d"); pat = re.compile(rf"TBL-{n} practice exam{' B' if version == 'B' else ''} \(20 Q\)")
    k = 0
    try:
        for line in (DATA / "quiz_results.jsonl").read_text(encoding="utf-8").splitlines():
            if day in line and '"total"' in line:
                d = json.loads(line)
                if pat.search(str(d.get("title", ""))) and str(d.get("ts", "")).startswith(day): k += 1
    except Exception: pass
    return k

force = (sys.argv[2].upper() if len(sys.argv) > 2 else None)
use_b = bool(t.get("file_b")) and (force == "B" or (force is None and taken("A") > taken("B")))
file = t["file_b"] if use_b else t["file"]
subprocess.run([sys.executable, str(HERE / "pad_goto.py"), t["path"], str(t["page"])], cwd=str(HERE))
q = json.loads((DATA / "quizzes" / file).read_text(encoding="utf-8"))
q["id"] = time.time()
(DATA / "quiz.json").write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
print("opened", file)
