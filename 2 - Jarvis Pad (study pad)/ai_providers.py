"""🔌 AI providers for Jarvis Pad (Alex 11/8, modeled on his GRAPE-10 settings page).

An ORDERED list of provider slots (OpenRouter / Gemini / OpenAI / local Ollama, any number of keys each). chat() walks the
list top → bottom and uses the first slot that is enabled, has a key, can do the job (vision?), and is under its free-tier
limits; if a call fails (bad key, 429, outage, timeout) it falls through to the next one. Usage + estimated cost per slot
per day are logged.

Keys live in Windows Credential Manager (keyring service "jarvis-pad-ai", user = slot id), never in files or API replies.
The "openrouter" slot falls back to the riko .env key if Credential Manager has none (the way everything worked before).

  import ai_providers as ai
  r = ai.chat([{"role": "user", "content": "hi"}], job="grade", json_mode=True)   # -> {"content", "slot", "model", "usage"}
"""
import json, threading, time, urllib.request, urllib.error
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
CONFIG = DATA / "providers.json"
USAGE = DATA / "provider_usage.json"
SERVICE = "jarvis-pad-ai"
RIKO_ENV = Path(r"D:\Projects\jarvis-avatar\.env")
BASE = {"openrouter": "https://openrouter.ai/api/v1", "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
        "openai": "https://api.openai.com/v1", "ollama": "http://127.0.0.1:11434/v1"}
DEFAULT = {"providers": [
    {"id": "openrouter", "type": "openrouter", "label": "OpenRouter", "enabled": True, "model": "deepseek/deepseek-v4-flash",
     "vision_model": "google/gemini-3.8-flash", "temperature": 0.3, "costPer1M": 0.3, "rpm": 0, "rpd": 0, "free": False},
    {"id": "gemini-1", "type": "gemini", "label": "Gemini key 1", "enabled": False, "model": "gemini-3.5-flash-lite", "vision_model": "",
     "vision": True, "temperature": 0.2, "costPer1M": 0.07, "rpm": 15, "rpd": 1500, "free": True},
    {"id": "openai-1", "type": "openai", "label": "OpenAI key 1", "enabled": False, "model": "gpt-5-nano", "vision_model": "",
     "vision": True, "temperature": 1, "costPer1M": 0.05, "rpm": 0, "rpd": 0, "free": False},
    {"id": "ollama", "type": "ollama", "label": "Local: Ornith 1.5 (this PC)", "enabled": True, "model": "ornith-1.5:9b", "vision_model": "",
     "vision": True, "temperature": 0.3, "costPer1M": 0, "rpm": 0, "rpd": 0, "free": True},
]}
_lock = threading.Lock()

# 🧭 JOBS (Alex 11/8: "for certain tasks you pick what gets used first"). Each job has a preset or a custom order of slot ids,
# optional model overrides per provider type ("openrouter", "openrouter_vision", "gemini", ...), and a one-line why.
PRESETS = {"free-first": "Free tiers first (Gemini keys) → paid → this PC",
           "quality-first": "Best paid model first → free tiers → this PC",
           "local-first": "This PC first (private, free) → free tiers → paid",
           "cloud-free-only": "Free tiers only, then this PC (never paid)",
           "custom": "Custom order"}
JOBS = {
    "lesson-grade":  {"label": "🎓 Grade spoken answers (lesson mode)", "preset": "free-first", "vision": False,
                      "why": "Short, frequent, easy JSON. Gemini's free tier handles it; OpenRouter only if all 3 keys are busy."},
    "lesson-quiz":   {"label": "🧠 Mini quizzes from a lesson step", "preset": "free-first", "vision": False,
                      "why": "Small quizzes, cached after the first time: free is plenty."},
    "drawit":        {"label": "✏️ Draw It grading (looks at your drawing)", "preset": "free-first", "vision": True,
                      "why": "Gemini Flash can see pictures and is free; OpenRouter's Gemini Flash is the paid backup."},
    "baby-traps":    {"label": "👶🪤 Baby-mode + trap notes on every quiz", "preset": "free-first", "vision": False,
                      "models": {"openrouter_vision": "openai/gpt-6.1-sol"},
                      "why": "The biggest money-user (every quiz gets it). Text goes free; Label Hunt pictures still go to the strong vision model."},
    "practice-exam": {"label": "🧪 20-Q practice exams", "preset": "quality-first", "vision": False,
                      "models": {"openrouter": "openai/gpt-6.1-sol"},
                      "why": "Exam questions must be right: the strong model first (~8¢ each). Free tier only as a backup."},
    "picture-quiz":  {"label": "🖼️ Picture quizzes (embryo / anatomy figures)", "preset": "quality-first", "vision": True,
                      "why": "Bake-off 11/8: GPT-6.1 Sol + Gemini 4 Argon (alternating by chunk) used the pictures best with 0 errors; Haiku is the cheap backup. ~4-5¢ per quiz."},
    "screen-case":   {"label": "🩺 Screening Clinic: new patient script", "preset": "quality-first", "vision": False,
                      "models": {"openrouter": "openai/gpt-6.1-sol"},
                      "why": "One hidden script per patient must be medically consistent: the strong model (~3-5¢ per patient)."},
    "screen-patient": {"label": "🩺 Screening Clinic: patient answers your questions", "preset": "free-first", "vision": False,
                      "why": "Many short in-character replies from the script: free tier first."},
    "general":       {"label": "🔧 Anything else", "preset": "free-first", "vision": False, "why": "Default for new helpers."},
}

def log_external(slot_id, job, tokens, cost, ok=True, err=""):
    """Record a call a script made itself (e.g. picture quizzes alternating models) so it shows on /providers with its EXACT cost."""
    p = next((x for x in load()["providers"] if x["id"] == slot_id), {"id": slot_id, "costPer1M": 0})
    _record({**p, "costPer1M": 0}, int(tokens or 0), ok, job, err)
    if cost:
        with _lock:
            u = _usage(); s = u.setdefault(time.strftime("%Y-%m-%d"), {}).setdefault(slot_id, {})
            s["cost"] = round(s.get("cost", 0) + float(cost), 5); USAGE.write_text(json.dumps(u), encoding="utf-8")

def job_cfg(job, cfg=None):
    cfg = cfg or load()
    base = dict(JOBS.get(job) or JOBS["general"])
    base.update((cfg.get("jobs") or {}).get(job) or {})
    return base

def order_for(job, cfg=None):
    """The slots (enabled ones) in the order this job should try them."""
    cfg = cfg or load(); jc = job_cfg(job, cfg)
    ps = [p for p in cfg["providers"] if p.get("enabled")]
    local = [p for p in ps if p["type"] == "ollama"]
    free = [p for p in ps if p["type"] != "ollama" and p.get("free")]
    paid = [p for p in ps if p["type"] != "ollama" and not p.get("free")]
    pre = jc.get("preset", "free-first")
    if pre == "custom" and jc.get("order"):
        by = {p["id"]: p for p in ps}
        return [by[i] for i in jc["order"] if i in by]
    if pre == "free-first": return free + paid + local
    if pre == "quality-first": return paid + free + local
    if pre == "local-first": return local + free + paid
    if pre == "cloud-free-only": return free + local
    return ps

def load():
    if CONFIG.is_file():
        try: return json.loads(CONFIG.read_text(encoding="utf-8"))
        except Exception: pass
    return json.loads(json.dumps(DEFAULT))

def save(cfg):
    old = load()
    clean = {"providers": [{k: v for k, v in p.items() if k not in ("key", "has_key", "last4", "usage")} for p in cfg.get("providers", [])],
             "jobs": cfg.get("jobs", old.get("jobs", {}))}
    CONFIG.write_text(json.dumps(clean, indent=1, ensure_ascii=False), encoding="utf-8")

def get_key(p):
    if p["type"] == "ollama": return "ollama"
    try:
        import keyring
        k = keyring.get_password(SERVICE, p["id"])
        if k: return k
    except Exception: pass
    if p["type"] == "openrouter":
        try: return next(l.split("=", 1)[1].strip().strip('"') for l in RIKO_ENV.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("OPENROUTER_API_KEY"))
        except Exception: return None
    return None

def set_key(slot_id, key):
    import keyring
    if key: keyring.set_password(SERVICE, slot_id, key.strip())
    else:
        try: keyring.delete_password(SERVICE, slot_id)
        except Exception: pass

def public(cfg=None):
    """Config for the settings page: NO keys, just whether one is set + its last 4 characters."""
    cfg = cfg or load(); u = _usage()
    out = []
    for p in cfg["providers"]:
        k = get_key(p)
        out.append({**p, "has_key": bool(k), "last4": (k[-4:] if k and p["type"] != "ollama" else ""),
                    "key_from_env": p["type"] == "openrouter" and bool(k) and not _keyring_has(p["id"]), "usage": u.get(time.strftime("%Y-%m-%d"), {}).get(p["id"], {})})
    jobs = {}
    for j in JOBS:
        jc = job_cfg(j, cfg)
        jobs[j] = {**jc, "resolved": [p["id"] for p in order_for(j, cfg)],
                   "used_today": sum(((u.get(time.strftime("%Y-%m-%d"), {}).get(p["id"], {}).get("jobs") or {}).get(j, 0)) for p in cfg["providers"])}
    return {"providers": out, "jobs": jobs, "presets": PRESETS}

def save_jobs(jobs):
    cfg = load(); cur = cfg.get("jobs") or {}
    for j, v in (jobs or {}).items():
        if j in JOBS: cur[j] = {k: v[k] for k in ("preset", "order", "models", "why") if k in v}
    cfg["jobs"] = cur; save(cfg)

def _keyring_has(slot_id):
    try:
        import keyring; return bool(keyring.get_password(SERVICE, slot_id))
    except Exception: return False

def _usage():
    try: return json.loads(USAGE.read_text(encoding="utf-8"))
    except Exception: return {}

def _record(p, tokens, ok, job, err=""):
    with _lock:
        u = _usage(); day = time.strftime("%Y-%m-%d")
        u = {d: v for d, v in u.items() if d >= time.strftime("%Y-%m-%d", time.localtime(time.time() - 14 * 86400))}   # keep 2 weeks
        s = u.setdefault(day, {}).setdefault(p["id"], {"req": 0, "ok": 0, "fail": 0, "tokens": 0, "cost": 0.0, "recent": [], "jobs": {}, "last_err": ""})
        now = time.time()
        s["req"] += 1; s["ok" if ok else "fail"] += 1; s["tokens"] += tokens
        s["cost"] = round(s["cost"] + tokens / 1e6 * float(p.get("costPer1M") or 0), 5)
        s["recent"] = [t for t in s["recent"] if now - t < 60] + [now]
        s["jobs"][job] = s["jobs"].get(job, 0) + 1
        if err: s["last_err"] = err[:200]; s["last_err_t"] = now
        if ok: s["last_ok_t"] = now
        USAGE.write_text(json.dumps(u), encoding="utf-8")

def _under_limits(p):
    s = _usage().get(time.strftime("%Y-%m-%d"), {}).get(p["id"], {})
    if p.get("rpd") and s.get("req", 0) >= int(p["rpd"]): return False
    if p.get("rpm") and len([t for t in s.get("recent", []) if time.time() - t < 60]) >= int(p["rpm"]): return False
    return True

def _call(p, messages, model, json_mode, max_tokens, timeout, temperature):
    if p["type"] == "ollama":   # native API: thinking off (fast), images as base64 list
        msgs = []
        for m in messages:
            c = m["content"]
            if isinstance(c, list):
                txt = " ".join(x.get("text", "") for x in c if x.get("type") == "text")
                imgs = [x["image_url"]["url"].split(",", 1)[-1] for x in c if x.get("type") == "image_url"]
                msgs.append({"role": m["role"], "content": txt, **({"images": imgs} if imgs else {})})
            else: msgs.append(m)
        body = {"model": model, "messages": msgs, "stream": False, "think": False,
                "options": {"temperature": float(p.get("temperature", 0.3) if temperature is None else temperature), "num_predict": max_tokens, "num_ctx": 16384}}
        if json_mode: body["format"] = "json"
        r = json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout).read())
        c = r["message"].get("content") or ""
        if not c.strip(): raise RuntimeError("empty answer")
        return c, {"total_tokens": r.get("prompt_eval_count", 0) + r.get("eval_count", 0)}
    body = {"model": model, "messages": messages, "max_tokens": max_tokens,
            "temperature": float(p.get("temperature", 0.3) if temperature is None else temperature)}
    if json_mode: body["response_format"] = {"type": "json_object"}
    if p["type"] == "openrouter" and not any(isinstance(m.get("content"), list) for m in messages):
        body["reasoning"] = {"enabled": False}      # text jobs: no thinking (fast); some vision models REQUIRE thinking, so not for pictures
    def post(bd):
        req = urllib.request.Request(BASE[p["type"]] + "/chat/completions", json.dumps(bd).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {get_key(p)}"})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    try: r = post(body)
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")
        if e.code == 400 and "reasoning" in body and "mandatory" in msg.lower():   # this model must think → let it
            body.pop("reasoning"); r = post(body)
        else: raise urllib.error.HTTPError(e.url, e.code, msg[:200], e.headers, None)
    c = r["choices"][0]["message"].get("content") or ""
    if not c.strip(): raise RuntimeError("empty answer")
    return c, r.get("usage", {})

def chat(messages, job="general", vision=False, json_mode=False, max_tokens=2000, timeout=90, only=None, temperature=None):
    """Walk the ordered provider list; first success wins. Raises RuntimeError with every slot's error if all fail."""
    errs = []; cfg = load(); jc = job_cfg(job, cfg); ov = jc.get("models") or {}
    slots = [x for x in cfg["providers"] if x["id"] == only] if only else order_for(job, cfg)
    for p in slots:
        if vision and not (p.get("vision_model") or p.get("vision")): errs.append(f"{p['id']}: no vision"); continue
        if not get_key(p): errs.append(f"{p['id']}: no key"); continue
        if not only and not _under_limits(p): errs.append(f"{p['id']}: free-tier limit reached"); continue
        model = (ov.get(p["type"] + "_vision") or p.get("vision_model") if vision else None) or ov.get(p["type"]) or p["model"]
        try:
            c, usage = _call(p, messages, model, json_mode, max_tokens, timeout if p["type"] != "ollama" else max(timeout, 180), temperature)
            _record(p, int(usage.get("total_tokens") or 0), True, job)
            return {"content": c, "slot": p["id"], "label": p.get("label"), "model": model, "usage": usage}
        except urllib.error.HTTPError as e:
            msg = f"HTTP {e.code} {e.read()[:150].decode(errors='replace')}"
        except Exception as e:
            msg = str(e)[:200]
        _record(p, 0, False, job, msg); errs.append(f"{p['id']}: {msg}")
    raise RuntimeError(" | ".join(errs) or "no providers enabled")

def test(slot_id):
    t = time.time()
    try:
        r = chat([{"role": "user", "content": "Reply with exactly: OK"}], job="test", only=slot_id, max_tokens=20, timeout=40)
        return {"ok": True, "model": r["model"], "reply": r["content"][:40], "ms": round((time.time() - t) * 1000)}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}

def models(slot_id):
    p = next((x for x in load()["providers"] if x["id"] == slot_id), None)
    if not p: return {"error": "no such slot"}
    try:
        if p["type"] == "ollama":
            d = json.loads(urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=10).read())
            return {"models": sorted(m["name"] for m in d.get("models", []))}
        req = urllib.request.Request(BASE[p["type"]] + "/models", headers={"Authorization": f"Bearer {get_key(p)}"})
        d = json.loads(urllib.request.urlopen(req, timeout=20).read())
        ids = sorted(m.get("id", "").replace("models/", "") for m in d.get("data", []))
        return {"models": ids}
    except Exception as e:
        return {"error": str(e)[:200]}
