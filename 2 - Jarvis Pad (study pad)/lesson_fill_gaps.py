"""🎓 Make sure every lesson check can be answered from its notes (Alex 2026-11-01: "make sure all of the notes have the info I need").
For each 🧠 check, a cheap model compares its key points with the bullets + tables of the read steps it follows. Missing facts become
1-2 new bullets appended to the last read step before the check (marked "added": the PDF isn't changed, the pad panel shows them).
  python lesson_fill_gaps.py <slug>  [--dry]
"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

HERE = Path(__file__).parent
ENV = Path(r"D:\Projects\jarvis-avatar\.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass
MODEL = "deepseek/deepseek-v4-flash"
PROMPT = """A student must answer this question using ONLY the notes below. Decide whether the notes contain everything the key points need.
If something is missing, write 1-2 short new bullets (plain spoken-friendly sentences, exact terms in **bold**) that add exactly the missing facts.
Be medically accurate. Return ONLY JSON: {"complete": true|false, "missing": "...", "add": ["...", "..."]}

QUESTION: %s
ALSO ASKED AS: %s
KEY POINTS: %s

NOTES:
%s"""


def notes_for(steps, i):
    k = i - 1
    while k >= 0 and steps[k]["kind"] != "read": k -= 1
    last = k; txt = []
    while k >= 0 and steps[k]["kind"] == "read":
        s = steps[k]; t = "\n".join("- " + b for b in s.get("bullets", []))
        tb = s.get("table")
        if tb and tb.get("rows"): t += "\nTABLE: " + " | ".join(tb.get("head", [])) + "\n" + "\n".join(" | ".join(r) for r in tb["rows"])
        txt.insert(0, t); k -= 1
    return last, "\n".join(txt)


def ask(job):
    q, alt, key, notes = job
    for _ in range(3):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=90, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "messages": [{"role": "user", "content": PROMPT % (q, alt, "; ".join(key), notes)}],
                                    "response_format": {"type": "json_object"}, "reasoning": {"enabled": False}})
            c = r.json()["choices"][0]["message"]["content"]; return json.loads(c[c.find("{"):c.rfind("}") + 1])
        except Exception:
            pass
    return None


if __name__ == "__main__":
    slug = sys.argv[1]; dry = "--dry" in sys.argv
    f = HERE / "data" / "lessons" / f"{slug}.json"; L = json.loads(f.read_text(encoding="utf-8"))
    jobs, where = [], []
    for ci, ch in enumerate(L["chunks"]):
        for si, st in enumerate(ch["steps"]):
            if st.get("kind") != "check": continue
            last, notes = notes_for(ch["steps"], si)
            if last < 0: continue
            jobs.append((st.get("q", ""), st.get("alt", ""), st.get("key", []), notes)); where.append((ci, si, last))
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(ask, jobs))
    n = 0
    for (ci, si, last), d in zip(where, res):
        if not d or d.get("complete") or not d.get("add"): continue
        rd = L["chunks"][ci]["steps"][last]
        new = [b for b in d["add"][:2] if b and b not in rd.get("bullets", [])]
        if not new: continue
        n += len(new); print(f"{ci + 1}.{si + 1}: missing {d.get('missing', '')[:90]!r} -> +{len(new)} into step {ci + 1}.{last + 1}")
        if not dry:
            rd["bullets"] = rd.get("bullets", []) + new; rd["added"] = rd.get("added", 0) + len(new)
    if not dry:
        f.with_suffix(".json.bak").write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        f.write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(jobs)} checks, {n} bullets added" + (" (dry)" if dry else ""))
