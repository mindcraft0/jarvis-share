"""💡 Add a one-line WHY to every step of 🔢 Order Up! sequences that don't have one yet (Alex 2026-10-27: "tap for why").
Why = why this step comes at this point in the chain (cause -> effect), max ~16 words, plain words.
Uses the cheap helper model (DeepSeek flash) via OpenRouter; key from the riko .env, never printed.  Claude
  python add_order_whys.py ["data/quizzes/order_*.json"]
"""
import glob
import json
import sys
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
MODEL = "deepseek/deepseek-v4-flash"
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in
           Path(r"D:\Projects\jarvis-avatar\.env").read_text(encoding="utf-8").splitlines()
           if l.startswith("OPENROUTER_API_KEY"))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass

ASK = """For each medical-school sequence below, write one short WHY per step: why that step happens at that point in the
order (what causes it / what it leads to). Max 16 words each, plain words, accurate, no step numbers.
Return ONLY JSON: {"<id>": ["why for step 1", "why for step 2", ...], ...} with exactly one why per step.

"""


def main(pattern):
    files = [Path(f) for f in glob.glob(str(HERE / pattern))]
    todo = {}
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        if len(d.get("whys") or []) != len(d["steps"]):
            todo[f.stem] = (f, d)
    print(len(todo), "sequences need whys")
    ids = list(todo)
    for i in range(0, len(ids), 12):                     # 12 sequences per call
        chunk = {k: {"title": todo[k][1]["title"], "steps": todo[k][1]["steps"]} for k in ids[i:i + 12]}
        for attempt in range(3):
            try:
                r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=300,
                                  headers={"Authorization": f"Bearer {KEY}"},
                                  json={"model": MODEL, "temperature": 0.2,
                                        "messages": [{"role": "user", "content": ASK + json.dumps(chunk, ensure_ascii=False)}]})
                r.raise_for_status()
                txt = r.json()["choices"][0]["message"].get("content") or ""
                got = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
                break
            except (ValueError, KeyError, requests.RequestException) as e:
                print("  retry:", e)
        else:
            print("  gave up on a batch")
            continue
        for k, whys in got.items():
            if k in todo and isinstance(whys, list) and len(whys) == len(todo[k][1]["steps"]):
                f, d = todo[k]
                d["whys"] = [str(w).strip() for w in whys]
                f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                print("  💡", d["title"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/quizzes/order_*.json")
