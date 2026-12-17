"""🔥 "My misses" quiz (Alex 2026-10-22): every question he answered "I don't know" or got wrong on a pad quiz, pulled from
data/quiz_results.jsonl, into ONE review quiz (I-don't-know + confident misses first). Re-run any time to refresh.  Claude.
  python my_misses.py [--since 2026-10-15]
"""
import glob
import json
import sys
from pathlib import Path

D = Path(__file__).parent / "data"
since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else "2026-10-12"
by_title = {}
for f in glob.glob(str(D / "quizzes" / "*.json")):
    try:
        q = json.loads(Path(f).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        continue
    if q.get("items") and not str(q.get("title", "")).startswith("🔥 My misses"):   # never feed the review quiz back into itself
        by_title[q.get("title")] = q
seen, idk, wrong = set(), [], []
stars = {}                                                # ⭐ starred questions (latest toggle wins)
for line in (D / "quiz_results.jsonl").read_text(encoding="utf-8").splitlines():
    r = json.loads(line)
    if r.get("title") == "⭐ STAR" and r.get("item"):
        k = r["item"]["q"]
        if r.get("star"):
            stars[k] = (r.get("quizTitle") or "", r["item"])
        else:
            stars.pop(k, None)
starred = []
for k, (qt, it) in stars.items():
    it = dict(it); seen.add(k)
    it["q"] = f"<span style='opacity:.6;font-size:13px'>⭐ starred · {qt}</span><br>" + it["q"]
    starred.append(it)
for line in (D / "quiz_results.jsonl").read_text(encoding="utf-8").splitlines():
    r = json.loads(line)
    if (r.get("ts") or "") < since or r.get("title") not in by_title:
        continue
    quiz = by_title[r["title"]]
    first = {}
    for a in r.get("answers") or []:
        first.setdefault(a["i"], a)                       # his FIRST try at each question is what counts
    for i, a in first.items():
        if a.get("ok") or not (0 <= i < len(quiz["items"])):
            continue
        it = dict(quiz["items"][i])
        key = it["q"]
        if key in seen:
            continue
        seen.add(key)
        it["q"] = f"<span style='opacity:.6;font-size:13px'>{r['title']}</span><br>" + it["q"]
        (idk if a.get("idk") or (a.get("conf") or 0) >= 4 else wrong).append(it)
items = starred + idk + wrong
out = {"title": f"🔥 My misses ({len(items)}): ⭐ starred, then I-don't-knows + confident misses", "items": items}
(D / "quizzes" / "quiz_my_misses.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print(f"{len(items)} questions ({len(starred)} starred, {len(idk)} I-don't-know/confident misses, {len(wrong)} other misses)")
