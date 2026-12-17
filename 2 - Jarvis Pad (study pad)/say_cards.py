"""🗣 "Say it" cards (Alex 2026-11-01: "instead of its own study method it's just another type of sticky note card... that you can
highlight for the fire mode"). Every 🧠 check of a 🎓 lesson becomes a post-it on its page: tap it -> the notes it's about + the
question -> you say/type your answer -> graded (cheap model) -> tailored feedback. A cheap pass marks only the CONCEPTUAL ones 🔥
(why/how/mechanism); list-and-number recall stays with the multiple-choice quizzes. Re-running replaces this lesson's say cards.
  python say_cards.py <lesson slug e.g. cvp_tbl_4>
"""
import hashlib, json, re, sys
from pathlib import Path
import requests

DATA = Path(__file__).resolve().parent / "data"
ENV = Path(r"D:\Projects\jarvis-avatar\.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass


def notes_for(steps, i):
    k = i - 1
    while k >= 0 and steps[k]["kind"] != "read": k -= 1
    bullets, tables = [], []
    while k >= 0 and steps[k]["kind"] == "read":
        bullets[:0] = steps[k].get("bullets", [])
        if steps[k].get("table") and steps[k]["table"].get("rows"): tables.insert(0, steps[k]["table"])
        k -= 1
    return bullets, tables


def conceptual(qs):
    k = max(3, round(len(qs) / 3))                      # 🔥 about a third: only the ones worth explaining out loud
    prompt = (f"These are open study questions from one lecture. Pick the {k} MOST conceptual ones: the ones whose answer is a mechanism "
              "or a why/how explanation best learned by explaining it out loud (e.g. why a deflection is positive, how conduction spreads, "
              "why lead I + III = II). Do NOT pick questions that are mainly recall of lists, numbers, names, lead groups or positions. "
              'Return ONLY JSON {"pick":[question numbers]}.\n\n' + "\n".join(f"{i + 1}. {q}" for i, q in enumerate(qs)))
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=120, headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": "deepseek/deepseek-v4-flash", "messages": [{"role": "user", "content": prompt}],
                            "response_format": {"type": "json_object"}, "reasoning": {"enabled": False}})
    c = r.json()["choices"][0]["message"]["content"]; v = {int(x) for x in json.loads(c[c.find("{"):c.rfind("}") + 1]).get("pick", [])}
    return [i + 1 in v for i in range(len(qs))]


if __name__ == "__main__":
    slug = sys.argv[1]
    L = json.loads((DATA / "lessons" / f"{slug}.json").read_text(encoding="utf-8"))
    path, name = L["path"], L.get("name", slug)
    cards = []
    for ci, ch in enumerate(L["chunks"], 1):
        for si, st in enumerate(ch["steps"]):
            if st.get("kind") != "check" or not st.get("q"): continue
            b, t = notes_for(ch["steps"], si)
            prev = next((ch["steps"][k].get("page") for k in range(si - 1, -1, -1) if ch["steps"][k].get("kind") == "read"), st.get("page"))
            cards.append({"ci": ci, "si": si + 1, "page": prev or st.get("page") or 1, "st": st, "bullets": b, "tables": t})
    flags = conceptual([c["st"]["q"] for c in cards])
    for f in (DATA / "quizzes").glob(f"say_{slug}_*.json"): f.unlink()
    pins = {}
    for c, hy in zip(cards, flags):
        st = c["st"]; fn = f"say_{slug}_{c['ci']}_{c['si']}.json"
        q = st["q"]; short = re.sub(r"\s+", " ", q)[:60]
        (DATA / "quizzes" / fn).write_text(json.dumps({"type": "say", "title": f"🗣 {name} {c['ci']}.{c['si']}: {short}", "q": q,
            "alt": st.get("alt", ""), "key": st.get("key", []), "baby": st.get("baby", ""), "mcq": st.get("mcq"),
            "bullets": c["bullets"], "tables": c["tables"], "hy": hy, "items": [{"q": q}]}, ensure_ascii=False), encoding="utf-8")
        pins.setdefault(c["page"], []).append({"t": "quiz", "kind": "say", "file": fn, "label": "🗣 Say it" + (" 🔥" if hy else ""), "x": 0.86, "w": 0.12})
    for pg in range(1, 400):
        mf = DATA / "marks" / (hashlib.md5(f"{path}|{pg}".encode()).hexdigest()[:16] + ".json")
        if not mf.exists() and pg not in pins: continue
        old = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
        keep = [m for m in old if not str(m.get("file", "")).startswith(f"say_{slug}_")]
        for k, m in enumerate(pins.get(pg, [])): m["y"] = round(0.62 + 0.07 * k, 3)
        new = keep + pins.get(pg, [])
        if new != old: mf.write_text(json.dumps(new))
    print(f"{len(cards)} say cards ({sum(flags)} 🔥 conceptual) on {len(pins)} pages")
