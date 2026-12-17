"""Study Pad: a GoodNotes-style page you open on the iPad. Write on your lecture PDFs with the Apple Pencil,
and Jarvis (Claude) can see the page and draw back on it. Built for Alex, 2026-10-18.

Run:  python pad_server.py          then on the iPad open  http://YOUR-PC-TAILSCALE-IP:8130  (Tailscale)
                                     or on home Wi-Fi        http://YOUR-PC-LAN-IP:8130
- PDFs come from the HDM folder (any .pdf inside it).
- Your ink is saved per PDF page in data/ink/.
- Every few seconds after you write (and when you change page) the page you're looking at is saved as
  data/latest.png + data/latest.json, so when you ask Jarvis something he can look at it.
- The "Ask Jarvis" button also drops a message in the Hey Jarvis inbox with the picture attached.
- Jarvis's own marks (circles, arrows, notes) live in data/marks/; pad_annotate.py writes them and the
  page shows them within ~2 s, in purple, on their own layer.
"""
import base64
import subprocess
import threading
import urllib.request
import urllib.error
import hashlib
import re
import sys
import json
import os
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")          # where the PDFs live
INBOX = Path(r"D:\Projects\jarvis-avatar\helpers\claude_inbox.jsonl")
DATA = HERE / "data"
PREFS_DIR = DATA          # 🏷️ /api/prefs (Alex 11/15): small shared prefs the iPad + PC both use, e.g. data/sticker_jobs.json
PREF_KEYS = {"sticker_jobs", "ntm_progress", "ntm_clips"}   # ntm_progress = Name the Maneuver game progress (Alex 11/27)
for d in ("ink", "marks", "asks", "quizzes", "notes"):
    (DATA / d).mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get("PAD_PORT", 8130))
ALEXA = "http://127.0.0.1:8100"
def tts_wav(t):
    """🔊 cached WAV of `t` in Jarvis's voice (Kokoro :8100/tts), Piper :5002 as backup. Returns the file or None."""
    f = DATA / "tts" / ("j_" + hashlib.md5(t.encode("utf-8")).hexdigest() + ".wav")
    if f.is_file():
        return f
    for url, body in (("http://127.0.0.1:8100/tts", {"text": t}), ("http://127.0.0.1:5002/api/tts", {"text": t + "\n", "stream": False})):
        try:
            wav = urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60).read()
        except Exception:
            continue
        if wav[:4] == b"RIFF":
            f.parent.mkdir(exist_ok=True); f.write_bytes(wav)
            return f
    return None


def wav_ms(f):
    import wave
    try:
        with wave.open(str(f)) as w:
            return round(1000 * w.getnframes() / w.getframerate())
    except Exception:
        return round(1000 * max(0, f.stat().st_size - 44) / 48000)   # 24 kHz 16-bit mono guess


GRADE_MODEL = "deepseek/deepseek-v4-flash"


# 🧬 Glimmerlings (Alex 11/21): a local model invents a creature ability. SAFE: the model only fills a JSON
# template; we parse + whitelist + clamp here, nothing the model writes is ever executed.
GLIMMER_STATS = {"speed": (-0.3, 0.6), "gatherRate": (-0.3, 0.8), "glow": (0, 1.0), "swim": (0, 1.0), "jump": (0, 1.0),
                 "calmAura": (0, 1.0), "buildRate": (-0.3, 0.8), "sightRange": (-0.3, 0.8), "nightVision": (0, 1.0), "luck": (0, 0.5)}
GLIMMER_TRIGGERS = ("passive", "night", "near_water", "in_group")
GLIMMER_FALLBACK = [
    {"name": "Glow-sprint", "emoji": "✨", "description": "Glows and zooms around after dark.", "effects": [{"stat": "glow", "delta": 0.6}, {"stat": "speed", "delta": 0.3}], "trigger": "night"},
    {"name": "Pond-paddler", "emoji": "🌊", "description": "Learned to swim across the pond.", "effects": [{"stat": "swim", "delta": 1.0}], "trigger": "near_water"},
    {"name": "Berry-sense", "emoji": "🫐", "description": "Sniffs out berries from far away.", "effects": [{"stat": "sightRange", "delta": 0.5}, {"stat": "gatherRate", "delta": 0.3}], "trigger": "passive"},
    {"name": "Hum-of-calm", "emoji": "🎵", "description": "Hums a tune that cheers up nearby friends.", "effects": [{"stat": "calmAura", "delta": 0.7}], "trigger": "in_group"},
    {"name": "Hut-whisperer", "emoji": "🛖", "description": "Builds twice as eagerly.", "effects": [{"stat": "buildRate", "delta": 0.6}], "trigger": "passive"},
    {"name": "Moon-eyes", "emoji": "🌙", "description": "Sees perfectly in the dark.", "effects": [{"stat": "nightVision", "delta": 1.0}], "trigger": "night"},
    {"name": "Hopper", "emoji": "🐸", "description": "Hops over rocks and bushes.", "effects": [{"stat": "jump", "delta": 0.8}, {"stat": "speed", "delta": 0.1}], "trigger": "passive"},
    {"name": "Lucky-clover", "emoji": "🍀", "description": "Finds extra berries sometimes.", "effects": [{"stat": "luck", "delta": 0.4}], "trigger": "passive"},
]

def glimmer_clean(a):
    """Whitelist + clamp an ability dict; returns None if unusable."""
    if not isinstance(a, dict): return None
    effs = []
    for e in (a.get("effects") or [])[:3]:
        if not isinstance(e, dict): continue
        st = str(e.get("stat", ""))
        if st not in GLIMMER_STATS: continue
        try: d = float(e.get("delta", 0))
        except (TypeError, ValueError): continue
        lo, hi = GLIMMER_STATS[st]; effs.append({"stat": st, "delta": round(max(lo, min(hi, d)), 2)})
    if not effs: return None
    name = re.sub(r"[^\w \-']", "", str(a.get("name", "")))[:24].strip() or "Mutation"
    emoji = str(a.get("emoji", "🧬"))[:2] or "🧬"
    desc = re.sub(r"[<>]", "", str(a.get("description", "")))[:90]
    trig = a.get("trigger") if a.get("trigger") in GLIMMER_TRIGGERS else "passive"
    return {"name": name, "emoji": emoji, "description": desc, "effects": effs, "trigger": trig}

def glimmer_ability(b):
    import random
    ctx = {k: b.get(k) for k in ("name", "gen", "traits", "abilities", "biome", "timeOfDay", "colonySize")}
    prompt = ("You design one new ability for a tiny glowing creature in a cozy colony-sim game. "
              "Creature: " + json.dumps(ctx, ensure_ascii=False)[:600] + ". "
              "Reply with ONLY a JSON object, no prose: {\"name\": short catchy 1-3 words, \"emoji\": one emoji, "
              "\"description\": one fun sentence under 80 chars, \"effects\": [{\"stat\": one of "
              + ", ".join(GLIMMER_STATS) + ", \"delta\": number between -0.3 and 1.0}] (1-2 effects), "
              "\"trigger\": one of passive, night, near_water, in_group}. Make it fit the creature's traits.")
    try:
        import ai_providers                       # 🔌 OpenRouter via the existing router (keys stay in keyring, never touched here)
        r = ai_providers.chat([{"role": "user", "content": prompt}], job="glimmer", json_mode=True, max_tokens=400,
                              timeout=30, only="openrouter", temperature=0.9)
        c = r["content"]; a = glimmer_clean(json.loads(c[c.find("{"):c.rfind("}") + 1]))
        if a: return {**a, "by": r.get("slot")}
    except Exception:
        pass
    return {**random.choice(GLIMMER_FALLBACK), "by": "fallback"}

# 📖🏛️ Glimmerlings lore (Alex 11/21): words, sayings, clan and law NAMES only. Every effect is decided by the world server's
# whitelists; this returns short, character-filtered text. OpenRouter via ai_providers (keys stay in keyring, never touched).
def glimmer_lore(b):
    kind = str(b.get("kind", ""))
    ctx = json.dumps(b.get("context") or {}, ensure_ascii=False)[:700]
    asks = {
        "word": "Invent ONE new word in the creatures' own language for the concept given. Use mostly the sounds listed (consonants C, vowels V). 2-8 lowercase letters, not an English word. Return {\"word\": \"...\"}.",
        "saying": "Write ONE short proverb the creatures say, mixing 1-3 of their own words (from the vocabulary) with simple English. Under 60 characters. Return {\"text\": \"...\"}.",
        "clan": "Name a new clan of these creatures (2-3 words, cozy and nature-themed, may use one of their own words). Return {\"text\": \"...\"}.",
        "law": "Give a short, catchy name (2-5 words) to this new colony law. Return {\"text\": \"...\"}.",
        "omen": "One of the colony's two spirits just caused this event. Write it as a tiny family-friendly legend (cozy, no gore, nobody is evil). Return {\"name\": \"2-4 word title for the event\", \"text\": \"1-2 sentences under 140 characters\"}.",
        "lesson": "The colony survived this threat and its wise Keepers turned it into a short lesson to remember (like a proverb with practical advice). Under 75 characters. Return {\"text\": \"...\"}.",
        "book": "The colony invented writing. Give a short, charming title (2-6 words) for the book that records this lesson. Return {\"text\": \"...\"}.",
    }
    if kind not in asks:
        return {"ok": False}
    prompt = ("You write flavour text for tiny glowing creatures in a cozy colony-sim game. Context: " + ctx + ". " + asks[kind]
              + " Only plain letters, spaces and basic punctuation. Reply with ONLY the JSON object.")
    try:
        import ai_providers
        r = ai_providers.chat([{"role": "user", "content": prompt}], job="glimmer_lore", json_mode=True, max_tokens=200,
                              timeout=30, only="openrouter", temperature=1.0)
        c = r["content"]; d = json.loads(c[c.find("{"):c.rfind("}") + 1])
        if kind == "word":
            w = re.sub(r"[^a-z]", "", str(d.get("word", "")).lower())
            return {"ok": 2 <= len(w) <= 9, "word": w, "by": r.get("slot")}
        clean = lambda v, n: " ".join(re.sub(r"[^A-Za-z0-9 ,.!?'\-]", "", str(v or "")).split())[:n]
        t = clean(d.get("text"), {"saying": 70, "clan": 24, "law": 32, "omen": 140, "lesson": 80, "book": 40}[kind])
        if kind == "omen":
            return {"ok": bool(t), "text": t, "name": clean(d.get("name"), 28), "by": r.get("slot")}
        return {"ok": bool(t), "text": t, "by": r.get("slot")}
    except Exception:
        return {"ok": False}

def glimmer_proxy(path, body=None, timeout=5):
    """Pass-through to the Glimmerlings world server (node, 127.0.0.1:8165)."""
    req = urllib.request.Request("http://127.0.0.1:8165" + path, json.dumps(body).encode() if body is not None else None,
                                 {"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read())
        except Exception: return {"error": "world server error " + str(e.code)}
    except Exception:
        return {"error": "offline", "msg": "The Glimmerlings world server isn't running."}

def lesson_grade(q, key, answer):
    """🎓 lesson mode (Alex 10/31: "I say my best explanation... you decide to reread it or move on"): lenient gist check by a
    cheap model. Returns {ok, say}: say = one short spoken sentence of feedback."""
    if not answer.strip():
        return {"ok": False, "say": "No worries, let's look at it again."}
    try:
        prompt = ("You grade a medical student's SPOKEN answer (speech-to-text, so ignore typos, filler words and odd spellings of terms). "
                  "Be lenient: ok=true if he clearly got the main idea of the key points, even in plain words or partly. ok=false if he is "
                  "wrong, says he doesn't know, or misses the core idea. say = what to say back to him OUT LOUD: if ok, ONE short confirmation "
                  "that adds the exact term. If not ok, 2-3 short friendly sentences that re-explain it TAILORED to his answer: name the part he "
                  "got right (if any), then fix exactly what he missed or mixed up, in plain words with the exact term. Return ONLY JSON {\"ok\":true|false,\"say\":\"...\"}.\n"
                  f"QUESTION: {q}\nKEY POINTS: {'; '.join(key)}\nHIS ANSWER: {answer}")
        import ai_providers                       # 🔌 Alex 11/8: ordered providers with fallback (see /providers)
        r = ai_providers.chat([{"role": "user", "content": prompt}], job="lesson-grade", json_mode=True, max_tokens=2000, timeout=40)
        c = r["content"]; d = json.loads(c[c.find("{"):c.rfind("}") + 1])
        return {"ok": bool(d.get("ok")), "say": str(d.get("say", ""))[:300], "by": r["slot"]}
    except Exception as e:
        return {"ok": None, "say": "", "error": str(e)[:200]}


def compcheck_grade(title, ask, key, answer):
    """🗣 OPP comp-check "Say it" (Alex 11/15): he verbalizes the whole check out loud (speech-to-text). STRICT: ok only if he
    covered EVERY must item (gist / plain words fine, speech typos ignored). Returns {ok, say, hit[], missed[]}."""
    key = [str(k).strip() for k in (key or []) if str(k).strip()][:40]
    if not answer.strip():
        return {"ok": False, "say": "Nothing was said yet. Try it out loud.", "hit": [], "missed": key}
    try:
        items = "\n".join(f"{i + 1}. {k}" for i, k in enumerate(key))
        prompt = ("You are a FAIR, friendly osteopathic (OPP / OMM) competency-check examiner grading a 1st-year medical student. He was asked "
                  "to do a check and had to SAY OUT LOUD everything he would say and do. His answer is speech-to-text: ignore typos, filler words, "
                  "odd spellings of terms and word order. Plain words are fine if the meaning is right (e.g. 'turn the palm down' = pronate, "
                  "'is it okay if I touch you' = consent). Several items may overlap: one sentence of his can satisfy several items. Items marked 'Ex:' or 'e.g.' give EXAMPLE findings: ANY correct example of his own counts, he does not have to repeat that example. Overlapping items (e.g. a rubric line and a step about the same thing) must get the SAME verdict: both said or both not said. If an item wants an example, any example of his own counts, even a rough one.\n"
                  "Grade like a supportive real checker, not a nitpicker. For EACH numbered must item decide said=true if the main idea is there in any words (the gist / key action or finding; exact "
                  "degrees, seconds or reps may be approximate) and give a short quote from HIS answer as evidence. Imperfect or casual examples still count. said=false only if he clearly skipped it, "
                  "or said it plainly wrong (wrong side, wrong direction, wrong rib, swapped names).\n"
                  "say = 1-2 short friendly sentences said back to him: if everything was said, confirm; if not, name the most important missed "
                  "thing and what it should be, in words, never by item number.\n"
                  "Return ONLY JSON {\"items\":[{\"n\":1,\"said\":true,\"quote\":\"...\"}, ...one entry per item...],\"say\":\"...\"}.\n"
                  f"CHECK: {title}\nCHECKER ASKED: {ask}\nMUST ITEMS:\n{items}\nHIS SPOKEN ANSWER: {answer}")
        import ai_providers                       # 🔌 ordered providers with fallback (see /providers)
        r = ai_providers.chat([{"role": "user", "content": prompt}], job="lesson-grade", json_mode=True, max_tokens=3000, timeout=60, temperature=0)
        c = r["content"]; d = json.loads(c[c.find("{"):c.rfind("}") + 1])
        hit = set()
        for it in d.get("items") or []:
            try:
                n = int(str(it.get("n")).strip().rstrip('.')) - 1
            except (ValueError, AttributeError):
                continue
            if 0 <= n < len(key) and it.get("said") is True:
                hit.add(n)
        missed = [n for n in range(len(key)) if n not in hit]          # anything not clearly said = missed (strict)
        return {"ok": not missed, "say": str(d.get("say", ""))[:400], "hit": [key[n] for n in sorted(hit)], "missed": [key[n] for n in missed], "by": r["slot"]}
    except Exception as e:
        return {"ok": None, "say": "", "hit": [], "missed": [], "error": str(e)[:200]}


def compcheck_ask(b):
    """💬 OPP guide "Ask Jarvis" (Alex 11/15): he asks a question about ONE comp check (before / during / after a Say it run).
    Cheap model answers as Jarvis, grounded in the card's steps + rubric. Returns {answer, say}."""
    q = str(b.get("question", "")).strip()[:600]
    if not q:
        return {"answer": "Ask me anything about this check!", "say": "Ask me anything about this check!"}
    title = str(b.get("title", ""))[:200]
    ask = str(b.get("ask", ""))[:400]
    steps = [str(x).strip()[:400] for x in (b.get("steps") or []) if str(x).strip()][:30]
    rub = [str(x).strip()[:300] for x in (b.get("rub") or []) if str(x).strip()][:30]
    tr = str(b.get("transcript") or "").strip()[:2500]
    res = str(b.get("result") or "").strip()[:20]
    hist = []
    for h in (b.get("history") or [])[-4:]:
        if isinstance(h, dict) and str(h.get("q", "")).strip():
            hist.append(f"Alex: {str(h.get('q', ''))[:300]}\nJarvis: {str(h.get('a', ''))[:500]}")
    try:
        prompt = ("You are Jarvis, Alex's friendly study buddy. Alex is a 1st-year osteopathic medical student (my school, OPP / OMM) practicing "
                  "for his competency-check practical. He is drilling ONE check and has a question about it.\n"
                  "Answer in BABY MODE: plain everyday words, 2-5 short sentences, warm, specific to THIS check (use its real landmarks, "
                  "positions, motions, words to say). Ground the answer in the my school card below: its steps and rubric WIN over anything else. "
                  "If the question goes beyond the card, answer from standard OMM / OPP knowledge but say so briefly (e.g. 'Not on your card, "
                  "but in general...'). NEVER make up my school-specific rules, points or grading details that are not on the card. "
                  "Answer ONLY what he asked: no greeting, no 'Hey Alex', and do not comment on his run unless he asks how he did (then use his last run and grade below). His words are speech-to-text (ignore typos).\n"
                  "Return ONLY JSON {\"answer\":\"...\",\"say\":\"...\"}. answer = the written reply (you may use **bold** for 1-2 key terms). "
                  "say = the same idea spoken out loud: no markdown, no symbols, no lists, at most 3 short sentences.\n"
                  f"CHECK: {title}\nCHECKER ASKS: {ask}\n"
                  f"RUBRIC (my school):\n" + ("\n".join("- " + x for x in rub) or "(none)") + "\n"
                  f"CARD STEPS (my school):\n" + ("\n".join(f"{i + 1}. {x}" for i, x in enumerate(steps)) or "(none)") + "\n"
                  + (f"HIS LAST SPOKEN RUN: {tr}\n" if tr else "")
                  + (f"LAST GRADE: {res}\n" if res else "")
                  + ("EARLIER IN THIS CHAT:\n" + "\n".join(hist) + "\n" if hist else "")
                  + f"ALEX ASKS: {q}")
        import ai_providers                       # 🔌 ordered providers with fallback (see /providers)
        r = ai_providers.chat([{"role": "user", "content": prompt}], job="lesson-grade", json_mode=True, max_tokens=1500, timeout=45, temperature=0.4)
        c = r["content"]
        try:
            d = json.loads(c[c.find("{"):c.rfind("}") + 1])
        except Exception:
            d = {"answer": c.strip(), "say": ""}
        ans = str(d.get("answer", "")).strip()[:1500]
        say = str(d.get("say", "")).strip() or re.sub(r"[*_#`>\[\]]", "", ans)
        say = re.sub(r"[*_#`]", "", say)[:500]
        return {"answer": ans, "say": say, "by": r["slot"]}
    except Exception as e:
        return {"answer": "", "say": "", "error": str(e)[:200]}


DRAW_MODELS = ["google/gemini-3.8-flash", "openai/gpt-6.1-sol"]   # cheap model that can SEE first, a stronger one as backup


def drawit_grade(d, png_b64, text):
    """✏️ Draw It (Alex 11/7): grade a hand drawing against the key points. Returns {ok, say, tips[]}."""
    prompt = ("You grade a 1st-year medical student's HAND DRAWING (pen on a tablet, white/colored ink on a dark background; messy handwriting "
              "and rough lines are fine). Judge the IDEA, not the art. ok=true if the drawing shows every MUST point of the key (roughly, any "
              "reasonable labels/abbreviations count). ok=false if a must point is missing, wrong, swapped (e.g. axes or labels mixed up), or the page is blank. "
              "say = ONE short friendly sentence (congratulate if ok; if not, name the main thing to fix). tips = if not ok, 1-3 SHORT plain-words notes, "
              "each naming one specific thing that is missing or wrong in HIS drawing and what it should be (teach it, baby mode). If ok, tips = []. "
              "Return ONLY JSON {\"ok\":true|false,\"say\":\"...\",\"tips\":[\"...\"]}.\n"
              f"TASK HE WAS GIVEN: {d.get('q', '')}\nKEY (must points): {'; '.join(d.get('key') or [])}\n"
              + (f"TEXT HE TYPED NEXT TO IT: {text}\n" if text.strip() else ""))
    import ai_providers                           # 🔌 ordered providers with fallback; only slots that can SEE are used
    try:
        rr = ai_providers.chat([{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": png_b64}}]}],
                               job="drawit", vision=True, max_tokens=1500, timeout=60)
        c = rr["content"]; r = json.loads(c[c.find("{"):c.rfind("}") + 1])
        return {"ok": bool(r.get("ok")), "say": str(r.get("say", ""))[:300], "tips": [str(t)[:300] for t in (r.get("tips") or [])][:3], "model": f'{rr["slot"]}:{rr["model"]}'}
    except Exception as e:
        return {"ok": None, "say": "", "tips": [], "error": str(e)[:300]}


def lesson_quiz(text, n=5):
    """🧠 "Quiz me on this" (Alex 11/1): n multiple-choice questions on a lesson step's notes, cached by text."""
    f = DATA / "lesson_quiz_cache" / (hashlib.md5(text.encode("utf-8")).hexdigest()[:16] + ".json")
    if f.is_file():
        return json.loads(f.read_text(encoding="utf-8"))
    prompt = (f"Write {n} multiple-choice questions for a 1st-year medical student that test ONLY the facts in these notes (start easy, end with one "
              "application question). 4 choices each, exactly one correct, plausible distractors from the same topic. why = one short sentence. "
              "baby = one plain-words sentence with an everyday analogy. Plain text, no markdown. Return ONLY JSON "
              '{"items":[{"q":"...","choices":["..","..","..",".."],"a":0,"why":"...","baby":"..."}]}\n\nNOTES:\n' + text)
    import ai_providers
    c = ai_providers.chat([{"role": "user", "content": prompt}], job="lesson-quiz", json_mode=True, max_tokens=4000, timeout=60)["content"]
    items = [it for it in json.loads(c[c.find("{"):c.rfind("}") + 1]).get("items", [])
             if isinstance(it.get("a"), int) and len(it.get("choices", [])) == 4]
    out = {"items": items}
    if items:
        f.parent.mkdir(exist_ok=True); f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


RIKO_AUDIO = Path(r"D:\Projects\jarvis-avatar\server\audio")   # where /say writes her clips
READ_GEN = [0, 0]                                       # ⏹ bumps on stop + on every read_say
SUB = {"text": "", "on": False, "t": 0, "n": 0}        # 🔊 Jarvis's live subtitle (from her page) for read-aloud sync
HY_CACHE = {}                                        # 🔥 quiz file -> (mtime, starred count)
VOICE = {"busy": False, "state": "", "speaking": False, "snap": 0}


def watch_voice():
    """When Alex starts talking to Jarvis (wake word, remote Select, or the pad's button), ask the pad for a
    fresh picture of the page he's on, so the question and the page arrive together."""
    was = False
    while True:
        try:
            with urllib.request.urlopen(ALEXA + "/voice_state", timeout=2) as r:
                v = json.load(r)
            VOICE.update(busy=bool(v.get("busy")), state=v.get("state", ""), speaking=bool(v.get("speaking")), transcript=v.get("transcript", ""))
            if VOICE["busy"] and not was and not VOICE["speaking"]:
                VOICE["snap"] = time.time()
            was = VOICE["busy"]
        except Exception:
            pass
        time.sleep(0.4)


def lecture_key(path):
    """'CVP (cardio)/week 1/.../TBL-2 ai slides (DARK).pdf' -> 'TBL-2' (both pad copies of a lecture count as one)."""
    import re
    m = re.search(r"(TBL|ILS|DSA|LAB)[ _-]?(\d+)", path or "", re.I)
    return f"{m.group(1).upper()}-{m.group(2)}" if m else (path or "").rsplit("/", 1)[-1][:40]


def pace_stats(path):
    """⏱️ Quiz pace per lecture (Alex 2026-10-29: "average my time per quiz and per question, try to beat my last lecture").
    Uses timed quiz results only (secs field). A record only counts with >= 80% first-try accuracy."""
    rows = []
    try:
        for line in (DATA / "quiz_results.jsonl").read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("secs") and r.get("total") and r.get("mode") in ("normal", "mastery") and r.get("path"):
                rows.append(r)
    except OSError:
        pass
    lec = {}
    for r in rows:
        k = lecture_key(r["path"])
        d = lec.setdefault(k, {"lecture": k, "quizzes": 0, "secs": 0.0, "questions": 0, "right": 0, "first_ts": r.get("ts", "")})
        d["quizzes"] += 1; d["secs"] += float(r["secs"]); d["questions"] += int(r["total"]); d["right"] += int(r.get("score", 0))
    for d in lec.values():
        d["per_quiz"] = round(d["secs"] / d["quizzes"], 1)
        d["per_q"] = round(d["secs"] / max(1, d["questions"]), 1)
        d["acc"] = round(100 * d["right"] / max(1, d["questions"]))
    cur = lec.get(lecture_key(path))
    prev = None
    if cur:
        older = [d for d in lec.values() if d["first_ts"] < cur["first_ts"] and d["quizzes"] >= 3]
        prev = max(older, key=lambda d: d["first_ts"]) if older else None
    ranked = sorted([d for d in lec.values() if d["quizzes"] >= 3 and d["acc"] >= 80], key=lambda d: d["per_q"])
    return {"cur": cur, "prev": prev, "best": ranked[0] if ranked else None}


SEM = Path(r"C:\Users\YOU\Desktop\OMS semester 1")
UNLOCK = {"busy": set(), "lock": threading.Lock()}


def anki_unlock(b):
    """🔓 (Alex 2026-11-01: "yes" to auto-unlock) a finished pad quiz turns on its Anki cards right away: finds the lecture whose
    "<prefix> anki map.json" has this quiz's slug and runs pad_to_anki_schedule.py on it in the background (right first try ->
    review in 1-3 days, misses -> new). Anki closed = nothing happens; it catches up the next time a quiz is finished."""
    try:
        files = [f.name for f in (DATA / "quizzes").glob("*.json") if f.stem.split("_")[0] in ("quiz", "io")
                 and json.loads(f.read_text(encoding="utf-8")).get("title") == b.get("title")]
        if b.get("game_file"): files.append(str(b["game_file"]))
        maps = {}
        for mp in SEM.glob("*/week*/*/build/* anki map.json"):
            try: maps[json.loads(mp.read_text(encoding="utf-8"))["slug"]] = mp
            except Exception: pass
        hit = next((mp for f in files for slug, mp in maps.items() if re.match(rf"(quiz|io)_{re.escape(slug)}_", f)), None)
        if not hit: return
        lec, prefix = hit.parent.parent, hit.name[: -len(" anki map.json")]
        with UNLOCK["lock"]:
            if str(lec) in UNLOCK["busy"]:
                UNLOCK.setdefault("again", set()).add(str(lec)); return
            UNLOCK["busy"].add(str(lec))
        def run():
            try:
                import subprocess
                r = subprocess.run([sys.executable, str(SEM / "cvp" / "general" / "pad_to_anki_schedule.py"), str(lec), prefix],
                                   capture_output=True, text=True, timeout=300, cwd=str(SEM / "cvp" / "general"), env={**os.environ, "PYTHONUTF8": "1"})
                (DATA / "beacon.log").open("a", encoding="utf-8").write(time.strftime("%H:%M:%S") + f" anki auto-unlock {prefix}: " + (r.stdout.strip().splitlines() or [r.stderr.strip()[-150:]])[-1][:200] + "\n")
            finally:
                UNLOCK["busy"].discard(str(lec))
                if str(lec) in UNLOCK.get("again", set()):
                    UNLOCK["again"].discard(str(lec)); anki_unlock(b)
        threading.Thread(target=run, daemon=True).start()
    except Exception as e:
        (DATA / "beacon.log").open("a", encoding="utf-8").write(f"anki auto-unlock error {e}\n")


def award_badge(b):
    """⭐ finished quiz → stamp its post-it(s): mastery run = gold 100%, otherwise best first-try %."""
    try:
        if b.get("mode") == "game" and b.get("game_file"):        # 🎮 game: first-try % on its sticky (100% = ✨ shiny card)
            pct = round(100 * b.get("score", 0) / max(1, b.get("total", 1)))
            for mf in (DATA / "marks").glob("*.json"):
                marks = json.loads(mf.read_text(encoding="utf-8")); hit = False
                for m in marks:
                    if m.get("t") == "game" and m.get("file") == b["game_file"] and pct > m.get("best", -1):
                        m["best"] = pct; hit = True
                if hit: mf.write_text(json.dumps(marks))
            return
        files = {f.name for f in (DATA / "quizzes").glob("*.json")
                 if json.loads(f.read_text(encoding="utf-8")).get("title") == b.get("title")}
        if not files: return
        if b.get("mode") == "redo": return                         # 🔁 redo-my-misses round: practice only, no badge change
        if b.get("mode") == "skim":                                # ⚡ skim pass = a level below gold (Alex 2026-10-29): stamps "skim", never "best"
            sp = round(100 * b.get("score", 0) / max(1, b.get("total", 1)))
            for nf in (DATA / "notes").glob("*.json"):
                try:
                    n = json.loads(nf.read_text(encoding="utf-8")); hit = False
                    for q in n.get("quizzes", []):
                        if q.get("file") in files and sp >= q.get("skim", -1):
                            q["skim"] = sp; hit = True
                    if hit: nf.write_text(json.dumps(n, ensure_ascii=False), encoding="utf-8")
                except (OSError, ValueError):
                    pass
            for mf in (DATA / "marks").glob("*.json"):
                marks = json.loads(mf.read_text(encoding="utf-8")); hit = False
                for m in marks:
                    if m.get("t") == "quiz" and m.get("file") in files and sp >= m.get("skim", -1):
                        m["skim"] = sp; hit = True
                if hit: mf.write_text(json.dumps(marks))
            return
        pct = 100 if b.get("mode") == "mastery" else round(100 * b.get("score", 0) / max(1, b.get("total", 1)))
        for nf in (DATA / "notes").glob("*.json"):                 # 🧠 quizzes made from a note: best score in the note's list
            try:
                n = json.loads(nf.read_text(encoding="utf-8")); hit = False
                for q in n.get("quizzes", []):
                    if q.get("file") in files and pct >= q.get("best", -1):
                        q["best"] = pct; hit = True
                if hit: nf.write_text(json.dumps(n, ensure_ascii=False), encoding="utf-8")
            except (OSError, ValueError):
                pass
        for mf in (DATA / "marks").glob("*.json"):
            marks = json.loads(mf.read_text(encoding="utf-8")); hit = False
            for m in marks:
                if m.get("t") == "quiz" and m.get("file") in files and pct >= m.get("best", -1):
                    m["best"] = pct; m["first"] = max(m.get("first", 0), round(100 * b.get("score", 0) / max(1, b.get("total", 1)))); hit = True
            if hit: mf.write_text(json.dumps(marks))
    except Exception as e:
        print("badge error", e)


def key(path, page):
    return hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16]


def safe_pdf(rel):
    # abspath (not resolve) so linked course folders inside hdm/ (e.g. "CVP (cardio)" -> ../cvp) are allowed
    p = Path(os.path.abspath(ROOT / rel))
    if ".." in Path(rel).parts or Path(os.path.abspath(ROOT)) not in p.parents or p.suffix.lower() != ".pdf" or not p.is_file():
        raise ValueError("not a PDF in the HDM folder")
    return p


def list_pdfs():
    out = []
    for p in ROOT.rglob("*.pdf"):
        rel = p.relative_to(ROOT).as_posix()
        if "/." in "/" + rel:
            continue
        out.append({"path": rel, "mtime": p.stat().st_mtime})
    out.sort(key=lambda x: x["path"].lower())
    return out


MIRROR = "http://127.0.0.1:8132"
# 🪩 Disco remote (Alex 11/7): /disco page opened by the triple clap. The page polls /api/disco (lights state + play/pause
# commands from the clap / goodnight) and pings so the clap knows it's already open.
LIGHTS = Path(r"D:\Projects\lights")
PY313W = r"C:\Users\YOU\AppData\Local\Programs\Python\Python313\pythonw.exe"
DISCO = {"seq": 0, "cmd": None, "ping": 0.0, "run": False, "run_t": 0.0}
PADMU = {"state": {}, "t": 0.0, "seq": 0, "cmd": None}   # 🎵 pad music/DJ state + remote stop (Alex 11/12: bedtime should stop DJ Jarvis)
def disco_running():
    if time.time() - DISCO["run_t"] < 3: return DISCO["run"]
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'disco\\.py' } | Measure-Object).Count"],
                             capture_output=True, text=True, timeout=8, creationflags=0x08000000).stdout.strip()
        DISCO["run"] = (out or "0") != "0"
    except Exception:
        pass
    DISCO["run_t"] = time.time()
    return DISCO["run"]
SONGS = {"mine": Path(r"C:\Users\YOU\Music\mp3"), "classical": Path(r"C:\Users\YOU\Music\classical\Spotify")}   # never X songs (explicit)


def mirror(path, body=None, timeout=8):
    """Call anki_mirror.py; start it once if it's not running. Returns (status, bytes, content-type)."""
    import subprocess
    for attempt in (1, 2):
        try:
            req = urllib.request.Request(MIRROR + path, json.dumps(body).encode() if body is not None else None,
                                         headers={"Content-Type": "application/json"})
            r = urllib.request.urlopen(req, timeout=timeout)
            return r.status, r.read(), r.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), "application/json"
        except Exception:
            if attempt == 2:
                return 503, json.dumps({"error": "Anki mirror didn't start"}).encode(), "application/json"
            subprocess.Popen([r"C:\Users\YOU\AppData\Local\Programs\Python\Python310\python.exe", str(HERE / "anki_mirror.py")],
                             cwd=str(HERE), creationflags=0x08000000)   # CREATE_NO_WINDOW
            time.sleep(2.5)


def anki(action, **params):
    """One AnkiConnect call (desktop Anki on this PC). Returns result; raises on AnkiConnect error."""
    req = urllib.request.Request("http://127.0.0.1:8765", json.dumps({"action": action, "version": 6, "params": params}).encode())
    r = json.loads(urllib.request.urlopen(req, timeout=30).read())
    if r.get("error"):
        raise RuntimeError(r["error"])
    return r.get("result")


def save_png(data_url, dest):
    raw = base64.b64decode(data_url.split(",", 1)[1])
    dest.write_bytes(raw)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")   # her avatar page (:5173) fetches sounds from here
        self.end_headers()
        self.wfile.write(body)

    def send_pdf(self, f, ctype="application/pdf"):
        st = f.stat(); size = st.st_size; etag = f'"{int(st.st_mtime)}-{size}"'
        # no 304s: a browser holding only some byte ranges got "not modified" for the rest and pdf.js
        # waited forever (black pages, 2026-10-19). Ranges already keep each fetch small.
        rng = self.headers.get("Range", "")
        start, end, code = 0, size - 1, 200
        if rng.startswith("bytes="):
            a, _, b = rng[6:].split(",")[0].partition("-")
            if a: start, end = int(a), (min(int(b), size - 1) if b else size - 1)
            else: start = max(0, size - int(b))           # "bytes=-N" = the last N bytes
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206: self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("ETag", etag)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with f.open("rb") as fh:
            fh.seek(start); left = end - start + 1
            while left > 0:
                chunk = fh.read(min(1 << 20, left))
                if not chunk: break
                self.wfile.write(chunk); left -= len(chunk)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self.send(200, (HERE / "pad.html").read_bytes(), "text/html; charset=utf-8")
            if u.path in ("/side", "/facetime"):   # 🖥️ second-monitor dashboard / 📱 FaceTime Jarvis on the phone (Alex 11/25)
                return self.send(200, (HERE / (u.path[1:] + ".html")).read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/current":         # 🖥️ /side follows the pad: the PDF + page Alex is on (data/latest.json, written on every page turn)
                f = DATA / "latest.json"
                try: cur = json.loads(f.read_text(encoding="utf-8"))
                except (OSError, ValueError): cur = {}
                cur.pop("star", None)
                try: cur["active"] = float((DATA / "pad_last_active").read_text())
                except (OSError, ValueError): pass
                return self.send(200, cur)
            if u.path == "/api/games":           # 🎮 /side games list: every .html under HDM .../General/Games (no backups)
                gdir = (ROOT / "week 3" / "General" / "Games").resolve(); out = []
                for g in sorted(gdir.rglob("*.html")):
                    rel = g.relative_to(gdir).as_posix()
                    if ".bak" in g.name or rel.count("/") > 2 or "/web/" in "/" + rel: continue
                    out.append({"path": rel, "name": g.stem.replace("_", " "), "dir": rel.rsplit("/", 1)[0] if "/" in rel else ""})
                return self.send(200, out)
            if u.path == "/screening":           # 🩺 Screening Clinic (Week 12 psych screenings game, Alex 11/24)
                return self.send(200, (HERE / "screening.html").read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/api/glimmer/"):   # ✨ Glimmerlings: phones/iPad are windows into the PC's world server
                sub = u.path[len("/api/glimmer"):]
                if sub in ("/state", "/creature", "/abilities", "/history"):
                    return self.send(200, glimmer_proxy(sub + ("?" + u.query if u.query else "")))
            if u.path in ("/providers", "/providers.html"):   # 🔌 AI providers settings (Alex 11/8, GRAPE-style)
                return self.send(200, (HERE / "providers.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/providers":
                import ai_providers; return self.send(200, ai_providers.public())
            if u.path == "/api/provider_models":
                import ai_providers; return self.send(200, ai_providers.models(q.get("id", "")))
            if u.path in ("/plan", "/plan.html"):     # 📅 today's study plan + TBL checklist (Alex 11/8)
                return self.send(200, (HERE / "plan.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/plan":           # 📅 plan blocks + each TBL test's scores (first try = the 'score' of a finished run)
                plan = json.loads((DATA / "plan_today.json").read_text(encoding="utf-8"))
                tests = json.loads((DATA / "tbl_tests.json").read_text()) if (DATA / "tbl_tests.json").is_file() else {}
                runs = {}
                try:
                    for line in (DATA / "quiz_results.jsonl").read_text(encoding="utf-8").splitlines():
                        try: d = json.loads(line)
                        except Exception: continue
                        mt = re.search(r"TBL-(\d) practice (?:exam|test)", str(d.get("title", "")), re.I)   # 🧪 our exam or his older "Practice Test" stickies
                        if mt and d.get("total") and str(d.get("ts", "")).startswith(plan.get("date", "")):   # today's runs only
                            runs.setdefault(f"tbl_test_{mt.group(1)}.json", []).append({"ts": d.get("ts"), "pct": round(100 * d["score"] / d["total"]), "score": d["score"], "total": d["total"]})
                except Exception: pass
                status = {}
                for n in range(1, 7):
                    fid = f"tbl_test_{n}.json"; rr = runs.get(fid, [])
                    status[str(n)] = {"ready": str(n) in tests, "runs": rr, "best": max([r["pct"] for r in rr], default=None),
                                      "path": tests.get(str(n), {}).get("path"), "page": tests.get(str(n), {}).get("page")}
                return self.send(200, {"plan": plan, "tbl": status, "now": time.strftime("%H:%M")})
            if u.path == "/api/plan_open":      # 📅 open TBL n's practice exam on the pad (page + pops the quiz)
                n = str(q.get("n", "")); tests = json.loads((DATA / "tbl_tests.json").read_text())
                t = tests.get(n)
                if not t: return self.send(404, {"error": "not ready"})
                subprocess.Popen([sys.executable, str(HERE / "plan_open.py"), n], cwd=str(HERE), creationflags=0x08000000)
                return self.send(200, {"ok": True})
            if u.path in ("/disco", "/disco.html"):   # 🪩 Disco remote page
                return self.send(200, (HERE / "disco.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/disco":          # 🪩 lights state + the last play/pause command (seq); ?ping=1 = the page is open
                if q.get("ping"): DISCO["ping"] = time.time()
                return self.send(200, {"running": disco_running(), "seq": DISCO["seq"], "cmd": DISCO["cmd"], "page_alive": time.time() - DISCO["ping"] < 6})
            if u.path == "/oppguide" or u.path.startswith("/oppguide/"):   # OPP comp-check study guide (local copy) for the iPad (Alex 11/16)
                gdir = Path("C:/Users/YOU/Desktop/OMS semester 1/opp/competency check/OPP Competency Checks (local)").resolve()
                rel = urllib.parse.unquote(u.path[len("/oppguide/"):]) if u.path.startswith("/oppguide/") else ""
                g = (gdir / (rel or "index.html")).resolve()
                types = {".html": "text/html; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
                         ".gif": "image/gif", ".svg": "image/svg+xml", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".mp4": "video/mp4"}
                if u.path == "/oppguide":
                    self.send_response(302); self.send_header("Location", "/oppguide/"); self.end_headers(); return
                if gdir not in g.parents or g.suffix.lower() not in types or not g.is_file() or ".bak" in g.name:
                    return self.send(404, {"error": "not in the OPP guide"})
                if g.suffix.lower() == ".mp4":
                    return self.send_pdf(g, "video/mp4")
                return self.send(200, g.read_bytes(), types[g.suffix.lower()])
            if u.path.startswith("/games/"):    # Alex's study games (HDM .../General/Games) so the iPad can open them
                g = (ROOT / "week 3" / "General" / "Games" / urllib.parse.unquote(u.path[7:])).resolve()
                gdir = (ROOT / "week 3" / "General" / "Games").resolve()
                if gdir not in g.parents or g.suffix.lower() not in (".html", ".png", ".jpg", ".jpeg", ".svg", ".js", ".css", ".mp4", ".vtt") or not g.is_file():
                    return self.send(404, {"error": "no such game"})
                if g.suffix.lower() == ".mp4":          # 🎬 TDP special-test clips (11/17): byte ranges so iPad Safari can seek
                    return self.send_pdf(g, "video/mp4")
                if g.suffix.lower() == ".vtt":
                    return self.send(200, g.read_bytes(), "text/vtt; charset=utf-8")
                ct = {".html": "text/html; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                      ".svg": "image/svg+xml", ".js": "text/javascript", ".css": "text/css"}[g.suffix.lower()]
                return self.send(200, g.read_bytes(), ct)
            if u.path.startswith("/media/"):    # pictures Jarvis puts on the page (pad_annotate.py --img)
                f = (DATA / "media" / urllib.parse.unquote(u.path[7:])).resolve()
                if (DATA / "media").resolve() not in f.parents or not f.is_file():
                    return self.send(404, {"error": "no such picture"})
                ctype = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                         ".webp": "image/webp", ".svg": "image/svg+xml", ".mp3": "audio/mpeg", ".wav": "audio/wav",
                         ".ogg": "audio/ogg", ".m4a": "audio/mp4"}.get(f.suffix.lower(), "application/octet-stream")
                if ctype.startswith("audio/"):  # 🎧 podcasts etc: byte ranges, or iPad Safari won't play/seek (11/14)
                    return self.send_pdf(f, ctype)
                return self.send(200, f.read_bytes(), ctype)
            if u.path == "/api/beacon":         # debug pings from her avatar page on the iPad (sound playback)
                with (DATA / "beacon.log").open("a", encoding="utf-8") as f:
                    f.write(time.strftime("%H:%M:%S ") + urllib.parse.parse_qs(u.query).get("m", [""])[0] + chr(10))
                return self.send(200, b"GIF89a", "image/gif")
            if u.path == "/api/device_mode":
                return self.send(200, json.loads(urllib.request.urlopen("http://127.0.0.1:8100/device_mode", timeout=5).read()))
            if u.path == "/api/pdfs":
                return self.send(200, list_pdfs())
            if u.path == "/pdf":                # byte ranges: the iPad fetches only the pages on screen (big GoodNotes exports)
                return self.send_pdf(safe_pdf(q["path"]))
            if u.path == "/api/stickers":       # 🧸 3D sticker pack (Microsoft Fluent Emoji, MIT) in data/media/stickers
                d = DATA / "media" / "stickers"
                return self.send(200, sorted(p.name for p in d.glob("*.png")) if d.exists() else [])
            if u.path == "/api/pace":           # ⏱️ this lecture's quiz pace vs the last lecture (pace_stats)
                return self.send(200, pace_stats(q.get("path", "")))
            if u.path == "/api/sub":
                return self.send(200, SUB)
            if u.path == "/api/bookmarks":      # 🔖 every quiz / note / match / link post-it in this PDF, in page order
                out = []
                def hy_count(name):                # 🔥 starred high-yield questions in a quiz file (tag_hy.py), cached by mtime
                    qf = DATA / "quizzes" / Path(name or "").name
                    try:
                        mt = qf.stat().st_mtime
                    except OSError:
                        return 0
                    c = HY_CACHE.get(qf.name)
                    if not c or c[0] != mt:
                        try:
                            d = json.loads(qf.read_text(encoding="utf-8"))
                            # top-level "hy" (label hunts, Order Ups, matches: hy_games.py) = the whole sticky; else count starred questions
                            c = (mt, (1 if d["hy"] else 0) if isinstance(d.get("hy"), bool) else sum(1 for it in d.get("items", []) if it.get("hy")))
                        except (OSError, ValueError):
                            c = (mt, 0)
                        HY_CACHE[qf.name] = c
                    return c[1]
                for n in range(1, int(q.get("pages", "300")) + 1):
                    f = DATA / "marks" / (key(q["path"], n) + ".json")
                    if not f.exists(): continue
                    for m in json.loads(f.read_text(encoding="utf-8") or "[]"):
                        if m.get("t") in ("quiz", "note", "link", "pin", "game"):
                            out.append({"page": n, "y": m.get("y", 0), "t": m["t"], "kind": m.get("kind"),
                                        "label": m.get("label") or m.get("url", ""), "best": m.get("best"), "skim": m.get("skim"), "file": m.get("file"),
                                        "hy": hy_count(m.get("file")) if m["t"] in ("quiz", "game") else 0})
                out.sort(key=lambda b: (b["page"], b["y"]))
                return self.send(200, out)
            if u.path in ("/api/ink", "/api/marks"):
                kind = "ink" if u.path == "/api/ink" else "marks"
                f = DATA / kind / (key(q["path"], q["page"]) + ".json")
                return self.send(200, f.read_bytes() if f.exists() else b"[]")
            if u.path == "/api/lesson":         # 🎓 the lesson built for this PDF (cvp/general/lesson_build.py), or {}
                for f in (DATA / "lessons").glob("*.json"):
                    try: L = json.loads(f.read_text(encoding="utf-8"))
                    except ValueError: continue
                    if L.get("path") == q.get("path"): return self.send(200, L)
                return self.send(200, {})
            if u.path == "/api/drawit":         # ✏️ Draw It task (data/drawits/<id>.json: {q, key[], title, hint, done})
                f = DATA / "drawits" / (Path(q.get("id", "x")).name + ".json")
                return self.send(200, f.read_bytes() if f.is_file() else b"{}")
            if u.path == "/api/sketch":         # 🗒 a sketch note's strokes (data/sketches/<id>.json)
                f = DATA / "sketches" / (Path(q.get("id", "x")).name + ".json")
                return self.send(200, f.read_bytes() if f.is_file() else b"{}")
            if u.path == "/api/notebook":       # 📓 one notebook per PDF (Alex 11/3): data/notebooks/<md5(path)>.json {html, ts}
                f = DATA / "notebooks" / (hashlib.md5(q.get("path", "").encode()).hexdigest()[:16] + ".json")
                return self.send(200, f.read_bytes() if f.is_file() else b"{}")
            if u.path == "/api/nb_inbox":       # 📥 entries Jarvis wrote for this PDF's notebook, waiting to be added (Alex 11/7: circled-? look-ups)
                f = DATA / "nb_inbox" / (hashlib.md5(q.get("path", "").encode()).hexdigest()[:16] + ".json")
                return self.send(200, f.read_bytes() if f.is_file() else b"[]")
            if u.path == "/api/notemarks":      # 🖍🩹 word marks on a note (data/notemarks/<note file>), anchored to the words, not x/y
                f = DATA / "notemarks" / Path(q.get("name", "x")).name
                return self.send(200, f.read_bytes() if f.is_file() else b"[]")
            if u.path == "/api/notefile":       # a 📝 note post-it's content (data/notes/<name>.json: title, html)
                f = DATA / "notes" / Path(q["name"]).name
                return self.send(200, f.read_bytes() if f.is_file() else b"{}")
            if u.path == "/api/quizfile":       # a saved quiz behind a 🟨 post-it (data/quizzes/<name>.json)
                name = Path(q["name"]).name
                f = DATA / "quizzes" / name
                return self.send(200, f.read_bytes() if f.is_file() else b"{}")
            if u.path == "/api/quiz":           # the current quiz Jarvis wrote (pad_quiz.py)
                f = DATA / "quiz.json"
                return self.send(200, f.read_bytes() if f.exists() else b"{}")
            if u.path == "/api/version":        # pad reloads itself when this changes (Claude updated pad.html)
                return self.send(200, {"v": (HERE / "pad.html").stat().st_mtime})
            if u.path == "/api/reply":          # 💬 Jarvis's latest written reply (pad_reply.py), shown + read aloud on the iPad
                f = DATA / "reply.json"
                rep = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
                since = urllib.parse.parse_qs(u.query).get("since", [None])[0]
                lf = DATA / "reply_log.jsonl"
                if since is not None and lf.exists():   # 💬 chat v2: every reply after `since` (not just the latest)
                    rep = dict(rep, all=[r for r in (json.loads(x) for x in lf.read_text(encoding="utf-8").splitlines()[-20:] if x.strip())
                                         if r.get("id", 0) > int(since or 0)])
                return self.send(200, rep)
            if u.path.startswith("/anki_media/"):  # 🃏 pictures inside Anki cards (remote Anki tab)
                name = urllib.parse.unquote(u.path[len("/anki_media/"):])
                r = anki("retrieveMediaFile", filename=name)
                if not r:
                    return self.send(404, {"error": "no such media"})
                import mimetypes
                body = base64.b64decode(r)
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(name)[0] or "application/octet-stream")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")   # re-recorded Say It clips must not stick
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
                return
            if u.path == "/api/ankiview":       # 📺 live picture of the desktop Anki window (anki_mirror.py)
                if "lo" in (u.query or ""):     # the iPad is watching Anki: card sounds go to the iPad, not the PC speakers
                    (DATA / "anki_remote_audio").write_text(str(time.time()))
                code, body, ctype = mirror("/frame.jpg" + ("?lo" if "lo" in (u.query or "") else ""))
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if u.path == "/api/songs":          # 🎻 Alex's clean song folder (the wake-alarm one; NEVER Music/X songs)
                import song_meta
                return self.send(200, song_meta.files(q.get("set") if q.get("set") in SONGS else "mine"))   # incl. merged folders (family member)
            if u.path == "/api/stemtrack":      # 🎚 AI stem light track (D:\Projects\stems\stems.py): drums/bass/vocals/other → 4 bulbs
                f = (Path(r"D:\Projects\stems\tracks") / (Path(q.get("f", "")).stem + ".json"))
                if not f.is_file():
                    return self.send(404, {"error": "no stem track"})
                return self.send(200, f.read_bytes(), "application/json")
            if u.path == "/api/songmeta":       # 💿 player: [{f, title, artist, album, dur, art}] (song_meta.py cache)
                import song_meta
                return self.send(200, song_meta.meta(q.get("set", "mine") if q.get("set") in SONGS else "mine"))
            if u.path == "/api/tts":            # 🔊 read-aloud in JARVIS'S OWN voice (Kokoro via :8100/tts, Alex 10/29: "it's like Jarvis' pet"); Piper :5002 = backup
                t = (q.get("t") or "").strip()[:800]
                if not t:
                    return self.send(400, {"error": "no text"})
                f = tts_wav(t)
                if not f:
                    return self.send(502, {"error": "no voice server answered (Jarvis :8100 and Piper :5002)"})
                return self.send(200, f.read_bytes(), "audio/wav")
            if u.path == "/api/songart":        # 💿 cover picture pulled from the song file
                import song_meta
                st = q.get("set") if q.get("set") in SONGS else "mine"
                f = DATA / "songart" / song_meta.art_name(st, q.get("f", ""))
                if not f.is_file():
                    return self.send(404, {"error": "no cover"})
                return self.send(200, f.read_bytes(), "image/jpeg")
            if u.path == "/api/song":
                import song_meta
                f = song_meta.locate(q.get("set") if q.get("set") in SONGS else "mine", q.get("f", ""))
                if not f:
                    return self.send(404, {"error": "no such song"})
                return self.send_pdf(f, "audio/mpeg" if f.suffix.lower() == ".mp3" else "audio/mp4")
            if u.path == "/api/music.mp3":      # 🎵 live stream of what the PC is playing (YouTube Music), see music.py
                import music
                mq = music.listen()
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                try:
                    while True:
                        self.wfile.write(mq.get(timeout=30))
                except Exception:
                    pass
                finally:
                    music.stop(mq)
                return
            if u.path == "/api/voice":          # pad polls: talking state + "send a fresh snapshot" requests
                return self.send(200, VOICE)
            if u.path == "/api/prefs":          # 🏷️ shared pad prefs: ?k=sticker_jobs -> {"v": <saved value or null>}
                k = q.get("k", "")
                if k not in PREF_KEYS: return self.send(404, {"error": "unknown pref"})
                f = PREFS_DIR / (k + ".json")
                return self.send(200, {"v": json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None})
            if u.path == "/api/goto":           # Claude asks the pad to open a PDF/page (pad_goto.py)
                f = DATA / "goto.json"
                return self.send(200, f.read_bytes() if f.exists() else b"{}")
            if u.path == "/api/marks_version":
                f = DATA / "marks" / (key(q["path"], q["page"]) + ".json")
                return self.send(200, {"v": f.stat().st_mtime if f.exists() else 0})
            return self.send(404, {"error": "not found"})
        except Exception as e:
            return self.send(400, {"error": str(e)})

    def do_OPTIONS(self):                   # 🗣 CORS preflight (Alex 11/15): the OPP guide posts here from file:// / claude.ai / tailnet
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        h = self.headers
        remote = h.get("X-Forwarded-For") or h.get("Tailscale-User-Login") or (h.get("Host") or "").split(":")[0] not in ("127.0.0.1", "localhost")
        if remote and u.path == "/api/active":   # 📱 follow-me: ONLY a real tap/key on the iPad/laptop counts (Alex 11/7: automatic posts after
            (DATA / "away_last_active").write_text(str(time.time()))   # Jarvis talked kept flipping to 'away' and muting the PC mic)
            return self.send(200, {"ok": True})
        if u.path == "/api/active":
            return self.send(200, {"ok": True})
        try:
            b = self.body()
            if u.path.startswith("/api/screen/"):   # 🩺 Screening Clinic: hidden patient script stays on the server (screening.py)
                import screening
                try:
                    return self.send(200, screening.handle(u.path, b))
                except Exception as e:
                    return self.send(502, {"error": str(e)[:300]})
            if u.path == "/api/device_mode":    # 💻/📱 toolbar button: which device Jarvis talks + listens on
                req = urllib.request.Request("http://127.0.0.1:8100/device_mode", json.dumps(b).encode(), {"Content-Type": "application/json"})
                return self.send(200, json.loads(urllib.request.urlopen(req, timeout=5).read()))
            if u.path == "/api/ink":
                # Jarvis's 🩹 tapes belong to the server file: a pad that loaded the page before Jarvis added/fixed tapes
                # used to save its stale copy back over them (TBL-2, Alex 2026-10-27/28). Keep the pad's own ink, keep the
                # server's jarvis tapes.
                f = DATA / "ink" / (key(b["path"], b["page"]) + ".json")
                try:
                    jar = [m for m in json.loads(f.read_text(encoding="utf-8") or "[]") if m.get("by") == "jarvis"]
                except (OSError, ValueError):
                    jar = []
                f.write_text(json.dumps([m for m in b["strokes"] if m.get("by") != "jarvis"] + jar))
                return self.send(200, {"ok": True})
            if u.path == "/api/marks":          # pad's "clear Jarvis marks" button
                (DATA / "marks" / (key(b["path"], b["page"]) + ".json")).write_text(json.dumps(b.get("marks", [])))
                return self.send(200, {"ok": True})
            if u.path == "/api/answer_light":   # 💡 each quiz answer {ok} → data/answer_events.jsonl; D:\Projects\lightsnswer_lights.py (if running) flashes the bulbs
                with (DATA / "answer_events.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"t": time.time(), "ok": bool(b.get("ok")), "src": "pad"}) + chr(10))
                return self.send(200, {"ok": True})
            if u.path == "/api/react":          # 🫧 quiz bubble: Jarvis reacts to each answer ({emote, expression} or {mood}; optional say)
                def fwd(path, body):
                    try:
                        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100" + path, data=json.dumps(body).encode(),
                                               headers={"Content-Type": "application/json"}), timeout=6).read()
                    except Exception:
                        pass
                def go():
                    if b.get("activity"):           # a quiz answer counts like an Anki card: ends a break, resets idle
                        fwd("/activity", {})
                    if b.get("mood") or b.get("emote"):
                        fwd("/react", {k: b[k] for k in ("mood", "emote", "expression") if b.get(k)})
                    if b.get("say"):
                        fwd("/say", {"text": str(b["say"])[:200]})
                threading.Thread(target=go, daemon=True).start()
                return self.send(200, {"ok": True})
            if u.path == "/api/quiz_ask":       # 🧠 "Send to Jarvis" on a quiz question: explain it (note = what confused him)
                note = (b.get("note") or "").strip()
                if b.get("voice"):                  # 🎙 Talk: don't post now. Park the question; the listener attaches it to his
                    (DATA / "quiz_ctx.json").write_text(json.dumps({**b, "t": time.time()}, ensure_ascii=False), encoding="utf-8")
                    return self.send(200, {"ok": True})   # voice message as QUIZ CONTEXT (one event instead of two)
                if b.get("explain"):
                    note = "(👶 Explain this card: tapped the one-tap button) Explain it like he's a baby. Pin a 💡 note with pad_note.py if it's worth keeping."
                img = None                         # 🦴 Picture Drill (Alex 11/9): the plate with the asked box outlined
                if str(b.get("img") or "").startswith("data:image/"):
                    img = DATA / "asks" / time.strftime("drill_%Y%m%d_%H%M%S.png")
                    try: save_png(b["img"], img)
                    except Exception: img = None
                if b.get("recheck"):               # 🔍 "Recheck this mask": the mask / expected answer for THIS box may be wrong
                    bx = b.get("box") or {}
                    ev = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "pad-drill-recheck", "pdf": b.get("path"), "page": b.get("page"),
                          "image": str(img) if img else None, "game": b.get("game"), "plate": b.get("plate"), "box": bx,
                          "text": (f"[🔍 RECHECK MASK in '{b.get('title')}'] Plate: {b.get('plate')} | Box #{bx.get('n')} at x={bx.get('x')}% y={bx.get('y')}% "
                                   f"w={bx.get('w')}% h={bx.get('h')}% of the plate image | Mask's expected answer: {b.get('correct')} | "
                                   f"Drill mode: {b.get('mode')} | Alex picked: {b.get('picked')} | Choices: {b.get('choices')} | "
                                   + (f"Alex's note: {note}" if note else "No note: he thinks this mask or its answer is wrong")),
                          "reply_with": ("RECHECK: look at the image (red box = the asked mask). Is the mask on the right label and is the expected answer right? "
                                         "If wrong: fix the Label Hunt tape/answer for that page (data/ink tape 'ans' + the io deck item) and rebuild the drill: "
                                         "python D:/Projects/study-pad/make_picdrill.py \"<pdf>\" \"<Name>\" --out \"<game path>\" (+ the same --pin-page args). "
                                         "Then tell him briefly with D:/Projects/study-pad/pad_reply.py (fixed / it was right + why).")}
                    with INBOX.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                    return self.send(200, {"ok": True})
                ev = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "pad-quiz-ask", "pdf": b.get("path"), "page": b.get("page"),
                      **({"image": str(img)} if img else {}),
                      "text": (f"[QUIZ QUESTION HELP from '{b.get('title')}'] Q: {b.get('q')} | Choices: {b.get('choices')} | "
                               f"Alex picked: {b.get('picked')} | Correct: {b.get('correct')} | Quiz explanation: {b.get('why')} | "
                               + ("🎙 He is SAYING his question out loud right now: it arrives as the next voice message. Wait for it and answer both together."
                                  if b.get("voice") else f"Alex's note: {note}" if note else "No note: this question just confused him, explain it simply")),
                      "reply_with": "Explain out loud with /say: simple, why the right answer is right and (if he missed) why his pick is wrong, plus a memory hook. Keep it short; he is mid-quiz."}
                with INBOX.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                return self.send(200, {"ok": True})
            if u.path == "/api/note_quiz":     # 🧠 note panel: "Quiz selected" / "Quiz whole note" (Alex 2026-10-28)
                ev = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "note-quiz", "pdf": b.get("path"), "page": b.get("page"),
                      "note_file": b.get("file"), "text": (f"[🧠 QUIZ FROM NOTE '{b.get('title')}' ({'selected lines' if b.get('lines') else 'whole note'})] "
                      + (" • ".join(b.get("lines") or []) or b.get("text", ""))[:3000]),
                      "reply_with": "Write a quiz (baby + traps) on exactly this, then: python pad_quiz.py quiz.json --note <note_file> (attaches it to the note's list)."}
                with INBOX.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                return self.send(200, {"ok": True})
            if u.path == "/api/notebook":       # 📓 save this PDF's notebook
                (DATA / "notebooks").mkdir(exist_ok=True)
                (DATA / "notebooks" / (hashlib.md5(b.get("path", "").encode()).hexdigest()[:16] + ".json")).write_text(
                    json.dumps({"path": b.get("path"), "html": b.get("html", ""), "ts": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False), encoding="utf-8")
                return self.send(200, {"ok": True})
            if u.path == "/api/providers":      # 🔌 save order/models/limits (keys are NOT accepted here)
                import ai_providers; ai_providers.save({"providers": b.get("providers") or []}); return self.send(200, ai_providers.public())
            if u.path == "/api/provider_key":   # 🔌 store/remove a key in Windows Credential Manager; never echoed back
                import ai_providers
                if not re.fullmatch(r"[a-z0-9-]{1,40}", str(b.get("id", ""))): return self.send(400, {"error": "bad id"})
                ai_providers.set_key(b["id"], str(b.get("key") or "")); return self.send(200, ai_providers.public())
            if u.path == "/api/provider_jobs":   # 🧭 per-job order/preset/models/why (Alex 11/8)
                import ai_providers; ai_providers.save_jobs(b.get("jobs") or {}); return self.send(200, ai_providers.public())
            if u.path == "/api/provider_test":
                import ai_providers; return self.send(200, ai_providers.test(str(b.get("id", ""))))
            if u.path == "/api/nb_add":          # 📓 "Add to notebook" from a note sticky (Alex 11/7): queue it like nb_add.py does
                f = DATA / "nb_inbox" / (hashlib.md5(b.get("path", "").encode()).hexdigest()[:16] + ".json")
                f.parent.mkdir(exist_ok=True)
                try: items = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
                except Exception: items = []
                items.append({"page": int(b.get("page") or 1), "title": str(b.get("title", ""))[:200], "html": str(b.get("html", "")), "ts": time.strftime("%Y-%m-%d %H:%M:%S")})
                f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
                return self.send(200, {"ok": True, "waiting": len(items)})
            if u.path == "/api/nb_inbox_clear":  # 📥 the pad added the first n inbox entries to the notebook → drop them
                f = DATA / "nb_inbox" / (hashlib.md5(b.get("path", "").encode()).hexdigest()[:16] + ".json")
                try: items = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
                except Exception: items = []
                items = items[int(b.get("n", 0)):]
                if items: f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
                elif f.is_file(): f.unlink()
                return self.send(200, {"ok": True, "left": len(items)})
            if u.path == "/api/notemarks":      # 🖍🩹 save a note's word marks [{k:'hl'|'bd', s:text, o:occurrence}]
                (DATA / "notemarks").mkdir(exist_ok=True)
                (DATA / "notemarks" / Path(b["name"]).name).write_text(json.dumps(b.get("marks", []), ensure_ascii=False), encoding="utf-8")
                return self.send(200, {"ok": True})
            if u.path == "/api/note_read":      # ✅ Alex marked a note as read: gold star on its post-it(s) (or remove it)
                done = 0
                for mf in (DATA / "marks").glob("*.json"):
                    marks = json.loads(mf.read_text(encoding="utf-8")); hit = False
                    for m in marks:
                        if m.get("t") == "note" and m.get("file") == b.get("file"):
                            if b.get("undo"):
                                m.pop("best", None)
                            else:
                                m["best"] = 100
                            hit = True; done += 1
                    if hit:
                        mf.write_text(json.dumps(marks))
                return self.send(200, {"ok": True, "marks": done})
            if u.path == "/api/drop":           # 📥 Claude hands a file from a browser tab to the PC (e.g. Brightspace's PDF of a pptx) -> data/drop/
                pass   # base64 is imported at the top: a local import here made it "referenced before assignment" in /api/voice_ask (fixed 11/4)
                name = Path(str(b.get("name", "drop.bin"))).name
                (DATA / "drop").mkdir(exist_ok=True); (DATA / "drop" / name).write_bytes(base64.b64decode(b.get("b64", "")))
                return self.send(200, {"ok": True, "bytes": (DATA / "drop" / name).stat().st_size})
            if u.path == "/api/sub":            # 🔊 her page: what she is saying right now (subtitle text + visible)
                if b.get("on") != SUB["on"] or b.get("text", "") != SUB["text"]:
                    SUB.update(text=str(b.get("text", ""))[:600], on=bool(b.get("on")), t=time.time(), n=SUB["n"] + 1)
                return self.send(200, {"ok": True})
            if u.path == "/api/dj":             # 🎙 DJ Jarvis (Alex 11/11): one short radio-DJ line between songs, cheap/free model
                cur, nxt = b.get("cur") or {}, b.get("next") or {}
                ctx, vibe, cands = b.get("ctx") or {}, str(b.get("vibe") or "").strip()[:120], (b.get("cands") or [])[:200]
                once = str(b.get("once") or "").strip()[:160]   # ⏭ one-time request for the NEXT song only (Alex 11/11)
                try:
                    import ai_providers, re as _re
                    where = ""
                    if ctx.get("lecture"):   # 📄 what he's studying right now (pad page text, Alex 11/11: "more custom")
                        where = (f"\nAlex is studying RIGHT NOW: {ctx.get('lecture')}, page {ctx.get('page')}. "
                                 f"Page text (for a quick, light, accurate nod, optional): {str(ctx.get('text', ''))[:350]}")
                    base = ("You are Jarvis, a warm, playful AI radio DJ for Alex, a med student studying for his cardiology midterm. "
                            "Write ONE short spoken line (MAX 18 words, ~6 seconds out loud, no emojis, no hashtags, no quotes) that smoothly hands off "
                            "from the song that's ending to the next one: name the next song and artist naturally. You may add a tiny playful nod to what "
                            "he's studying (only if it fits, keep it accurate) or a light pep talk. Vary the style. Sound natural out loud."
                            + where + (f"\nAlex's standing VIBE: {vibe}" if vibe else "")
                            + (f"\nAlex's request for THIS next song (top priority, overrides the vibe): {once}" if once else ""))
                    if (vibe or once) and cands:      # 🎚 vibe / ⏭ next-song box: she also PICKS the next song from his list
                        lst = "\n".join(f"{i}. {c.get('title', '')} by {c.get('artist', '')}" for i, c in enumerate(cands))
                        prompt = (base + f"\nENDING: {cur.get('title', '')} by {cur.get('artist', '')}\nPick the ONE song from this list that best fits his request (one-time request first if given, otherwise the vibe):\n{lst}\n"
                                  'Reply ONLY with JSON: {"pick": <number>, "line": "<the DJ line introducing YOUR pick>"}')
                        r = ai_providers.chat([{"role": "user", "content": prompt}], job="dj", max_tokens=400, timeout=25, temperature=0.9)
                        m = _re.search(r"\{.*\}", str(r["content"]), _re.S)
                        d = json.loads(m.group(0)) if m else {}
                        pick = d.get("pick"); pick = int(pick) if str(pick).strip().lstrip("-").isdigit() else -1
                        if not 0 <= pick < len(cands): pick = -1
                        line = " ".join(str(d.get("line", "")).replace('"', '').split())[:220]
                        return self.send(200, {"line": line, "pick": pick, "by": r.get("slot")})
                    prompt = base + f"\nENDING: {cur.get('title', '')} by {cur.get('artist', '')}\nNEXT: {nxt.get('title', '')} by {nxt.get('artist', '')}"
                    r = ai_providers.chat([{"role": "user", "content": prompt}], job="dj", max_tokens=300, timeout=20, temperature=1.0)
                    line = " ".join(str(r["content"]).replace('"', '').split())[:220]
                    return self.send(200, {"line": line, "by": r.get("slot")})
                except Exception as e:
                    return self.send(200, {"line": "", "error": str(e)[:200]})
            if u.path == "/api/compcheck_ask":   # 💬 OPP guide "Ask Jarvis": answer his question about this check (send() adds CORS)
                return self.send(200, compcheck_ask(b))
            if u.path == "/api/compcheck_grade":   # 🗣 OPP guide "Say it": strict, every must item (send() adds the CORS header)
                return self.send(200, compcheck_grade(str(b.get("title", "")), str(b.get("ask", "")), b.get("key") or [], str(b.get("answer", ""))))
            if u.path == "/api/glimmer/action":   # ✨ Glimmerlings: player actions go to the world server
                return self.send(200, glimmer_proxy("/action", b))
            if u.path == "/api/glimmer_lore":     # 📖 words/sayings/clan + law names (text only, filtered)
                return self.send(200, glimmer_lore(b))
            if u.path == "/api/glimmer_ability":   # 🧬 Glimmerlings: local AI invents a (whitelisted, clamped) ability
                return self.send(200, glimmer_ability(b))
            if u.path == "/api/lesson_grade":   # 🎓 lesson mode: did what Alex SAID get the gist? (cheap model, lenient)
                if b.get("grader") == "claude" and b.get("answer", "").strip():
                    # 🧠 Alex 10/31: "can we practice it going to you for a little bit... after an hour we'll see how much usage"
                    # -> the check goes to Claude's inbox; Claude answers with lesson_reply.py. No answer in 75 s = cheap model.
                    rid = hashlib.md5(f"{time.time()}{b.get('answer')}".encode()).hexdigest()[:8]
                    rf = DATA / "lesson_replies" / f"{rid}.json"; rf.parent.mkdir(exist_ok=True)
                    with INBOX.open("a", encoding="utf-8") as f:
                        f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "lesson",
                            "text": f"🎓 LESSON CHECK {rid} | Q: {b.get('q')} | KEY: {'; '.join(b.get('key') or [])} | HIS ANSWER: {b.get('answer')} "
                                    f"|| grade leniently (gist), reply FAST with: python D:/Projects/study-pad/lesson_reply.py {rid} ok|miss \"<what Jarvis says: ok = 1 short confirm + exact term; miss = 2-3 sentences re-explaining tailored to his answer>\" (no /say; the pad speaks it)"},
                            ensure_ascii=False) + "\n")
                    end = time.time() + 75
                    while time.time() < end:
                        if rf.is_file():
                            try: return self.send(200, {**json.loads(rf.read_text(encoding="utf-8")), "by": "claude"})
                            except ValueError: pass
                        time.sleep(0.3)
                return self.send(200, {**lesson_grade(b.get("q", ""), b.get("key") or [], b.get("answer", "")), "by": "cheap"})
            if u.path == "/api/drawit_grade":   # ✏️ Draw It: grade his drawing (cheap vision model), log the try, remember a pass
                did = Path(str(b.get("id", ""))).name
                f = DATA / "drawits" / (did + ".json")
                if not did or not f.is_file(): return self.send(404, {"error": "no such Draw It"})
                d = json.loads(f.read_text(encoding="utf-8"))
                png = str(b.get("png", ""))
                r = drawit_grade(d, png, str(b.get("text", "")))
                ts = time.strftime("%Y%m%d_%H%M%S")
                try:
                    (DATA / "drawits" / "tries").mkdir(parents=True, exist_ok=True)
                    (DATA / "drawits" / "tries" / f"{did}_{ts}.png").write_bytes(base64.b64decode(png.split(",", 1)[1]))
                except Exception: pass
                with (DATA / "drawits" / "tries.jsonl").open("a", encoding="utf-8") as lf:
                    lf.write(json.dumps({"ts": ts, "id": did, **r}, ensure_ascii=False) + "\n")
                if r.get("ok"):
                    d["done"] = True; d["tries"] = d.get("tries", 0) + 1
                else:
                    d["tries"] = d.get("tries", 0) + 1
                f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
                return self.send(200, r)
            if u.path == "/api/sketch":         # 🗒 save a sketch note: strokes + the PNG its sticker shows (data/media/sketch_<id>.png)
                sid = Path(str(b.get("id", ""))).name
                if not sid: return self.send(400, {"error": "no id"})
                (DATA / "sketches").mkdir(exist_ok=True)
                (DATA / "sketches" / f"{sid}.json").write_text(json.dumps({"strokes": b.get("strokes", []), "u": b.get("u"), "title": b.get("title", ""), "ts": time.time()}), encoding="utf-8")
                if b.get("png"):
                    (DATA / "media" / f"sketch_{sid}.png").write_bytes(base64.b64decode(b["png"].split(",")[-1]))
                return self.send(200, {"ok": True})
            if u.path == "/api/lesson_quiz":    # 🧠 "Quiz me on this" button in lesson mode
                try: return self.send(200, lesson_quiz(b.get("text", "")[:6000], int(b.get("n") or 5)))
                except Exception as e: return self.send(200, {"items": [], "error": str(e)[:200]})
            if u.path == "/api/lesson_log":     # 🎓 every check + timing (experiment: lesson mode vs the normal kit)
                with open(DATA / "lesson_results.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), **b}, ensure_ascii=False) + "\n")
                return self.send(200, {"ok": True})
            if u.path == "/api/read_stop":      # ⏹ read-aloud stop that really stops her voice (Alex 10/31: "you didn't actually stop reading")
                def cut():
                    for st in ({"state": "barge", "hold": 12}, {"state": "standby"}):   # barge = cut + drop queue (hold: refuse leftovers 12 s); standby clears 'busy'
                        try:
                            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100/voice_ui", json.dumps(st).encode(),
                                                                          {"Content-Type": "application/json"}), timeout=5).read()
                        except Exception:
                            pass
                cut()
                READ_GEN[0] += 1; READ_GEN[1] = 1
                def mop_up(n0=SUB["n"], gen=READ_GEN[0]):   # the server may still release 1-2 queued sentences: cut each one that starts
                    end = time.time() + 20
                    while time.time() < end and READ_GEN[0] == gen:   # a NEW read-aloud cancels the mop-up
                        time.sleep(0.25)
                        if SUB["n"] != n0:
                            n0 = SUB["n"]
                            if SUB["on"]: cut()
                threading.Thread(target=mop_up, daemon=True).start()
                return self.send(200, {"ok": True})
            if u.path == "/api/read_say":       # 👄 (a new sentence = a new read: cancels any pending stop mop-up + lifts the hold)
                if READ_GEN[1]:
                    READ_GEN[1] = 0
                    try:
                        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100/voice_ui", json.dumps({"state": "release"}).encode(),
                                                                      {"Content-Type": "application/json"}), timeout=5).read()
                    except Exception:
                        pass
                READ_GEN[0] += 1
            if u.path == "/api/read_say":       # 👄 read-aloud spoken BY JARVIS (/say = real lip sync wherever she is); pad waits `ms` per sentence
                t = str(b.get("text", "")).strip()[:800]
                if not t:
                    return self.send(400, {"error": "no text"})
                t0 = time.time() - 0.2
                try:                                 # /say returns once the clip is made + queued (it plays right after the one before)
                    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100/say", json.dumps({"text": t, "ack": True, "speed": b.get("speed")}).encode(),
                                                                  {"Content-Type": "application/json"}), timeout=60).read()
                except Exception as e:
                    return self.send(502, {"error": "Jarvis is offline: " + str(e)})
                ms = 0                               # her clip's real length: the newest output_*.wav she just wrote (no 2nd synthesis)
                try:
                    new = [f for f in RIKO_AUDIO.glob("output_*.wav") if f.stat().st_mtime >= t0]
                    if new: ms = wav_ms(max(new, key=lambda f: f.stat().st_mtime))
                except OSError:
                    pass
                return self.send(200, {"ms": ms or len(t) * 68})
            if u.path == "/api/quiz_progress":  # 🔓 one answered question (before the quiz is finished): log it + unlock its Anki card
                b.update(ts=time.strftime("%Y-%m-%d %H:%M:%S"), mode="partial")
                with (DATA / "quiz_results.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps(b, ensure_ascii=False) + "\n")
                anki_unlock(b)
                return self.send(200, {"ok": True})
            if u.path == "/api/quiz_result":    # score back to Jarvis; "more" = Alex wants another round
                b["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
                with (DATA / "quiz_results.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps(b, ensure_ascii=False) + "\n")
                award_badge(b)
                if b.get("mode") not in ("redo",): anki_unlock(b)   # 🔓 its Anki cards turn on right away
                if b.get("more"):
                    ev = {"ts": b["ts"], "via": "pad-quiz", "pdf": b.get("path"), "page": b.get("page"),
                          "text": f"[Quiz done: {b.get('score')}/{b.get('total')} on '{b.get('title')}'. Missed: {b.get('missed')}. "
                                  "Alex tapped for ANOTHER ROUND: write a new quiz with pad_quiz.py, focus on what he missed]"}
                    with INBOX.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                return self.send(200, {"ok": True})
            if u.path == "/api/active":         # Alex touched the pad (pen, finger, scroll)
                (DATA / "pad_last_active").write_text(str(time.time()))
                if b.get("padlog") is not None:  # 🎮 setup scan: raw buttons/axes as the iPad sees them
                    with (DATA / "gamepad_log.jsonl").open("a") as f:
                        f.write(json.dumps({"ts": time.strftime("%H:%M:%S"), "buttons": b["padlog"][0], "axes": b["padlog"][1]}) + "\n")
                    return self.send(200, {"ok": True})
                if b.get("gamepad"):            # 🎮 what the iPad says the remote is (for fixing button layouts)
                    (DATA / "gamepad.json").write_text(json.dumps(b))
                return self.send(200, {"ok": True})
            if u.path == "/api/reply":          # Claude posts a written reply for the pad's 💬 Jarvis panel
                f = DATA / "reply.json"
                old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
                rep = {"id": old.get("id", 0) + 1, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "text": b.get("text", ""), **({"html": True} if b.get("html") else {})}
                f.write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
                with (DATA / "reply_log.jsonl").open("a", encoding="utf-8") as lf:
                    lf.write(json.dumps(rep, ensure_ascii=False) + "\n")
                return self.send(200, rep)
            if u.path == "/api/voice_ask":      # 🎙 iPad-mic question (away from home): save audio → transcribe → inbox
                import shutil   # (subprocess is imported at the top: importing it here made it a local and broke 🪩 Disco "on", 11/7)
                ext = ".m4a" if "mp4" in b.get("mime", "") else ".webm"
                stamp = time.strftime("%Y%m%d_%H%M%S")
                aud = DATA / "asks" / f"voice_{stamp}{ext}"
                aud.parent.mkdir(exist_ok=True)
                aud.write_bytes(base64.b64decode(b["audio"]))
                riko = Path(r"D:\Projects\jarvis-avatar\server")   # folder 1's server (has .venv + pad_transcribe.py); change if you put it elsewhere
                try:
                    out = subprocess.run([str(riko / ".venv" / "Scripts" / "python.exe"), "pad_transcribe.py", str(aud)], cwd=riko,
                                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                                         env={**os.environ, "PYTHONUTF8": "1"})
                    text = (out.stdout.strip().splitlines() or [""])[-1].strip()
                except Exception as e:
                    text = ""
                    print("transcribe failed:", e)
                junk = ("closed captioning", "captions by", "thanks for watching", "thank you for watching", "subtitles by", "please subscribe")
                if not text or any(j in text.lower() for j in junk) and len(text) < 80:   # Whisper's "silence" hallucinations
                    text = (b.get("backup_text") or "").strip()     # 🔔 11/4: the iPad's live-subtitle transcript as a backup
                    if not text:
                        return self.send(200, {"text": "", "error": "could not hear anything"})
                img = DATA / "asks" / f"ask_{stamp}.png"
                if (DATA / "latest.png").exists():
                    shutil.copy(DATA / "latest.png", img)
                ev = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "pad-remote", "image": str(img), "pdf": b.get("path"),
                      "page": b.get("page"), "text": text,
                      "reply_with": ("Alex has the 🤖 avatar open on the iPad: answer with /say like at home (she talks on the iPad)"
                                     if b.get("avatar") else
                                     "Alex SPOKE via ⭐ with the avatar hidden = 📞 'phone call' mode (Alex 11/4): answer with /say "
                                     "(her voice + pink captions on the iPad), NOT pad_reply. The 💬 chat is for typing."
                                     if b.get("frame") else
                                     "Alex is AWAY from home (Jarvis Pad over Tailscale, spoke into the iPad mic): answer with "
                                     "D:/Projects/study-pad/pad_reply.py (shows in the pad's Jarvis panel + read aloud on the iPad), not /say")}
                with INBOX.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                return self.send(200, {"text": text})
            if u.path == "/api/music":          # 🎵 remote buttons for YouTube Music on the PC
                import music
                act = b.get("action")
                if act == "vol":
                    music.GAIN["v"] = max(0.0, min(1.0, float(b.get("v", 1))))
                elif act == "open":
                    music.open_player()
                elif act in music.KEYS:
                    music.media_key(act)
                else:
                    return self.send(400, {"error": "unknown music action"})
                return self.send(200, {"ok": True})
            if u.path == "/api/ankiinput":      # 📺 tap / key / scroll played into the desktop Anki window
                with (DATA / "ankiinput.log").open("a", encoding="utf-8") as f:   # debug: what the iPad/remote actually sends
                    f.write(time.strftime("%H:%M:%S ") + json.dumps(b) + "\n")
                code, body, ctype = mirror("/input", b)
                return self.send(code, json.loads(body or b"{}"))
            if u.path == "/api/anki":           # 🃏 remote Anki tab: drive desktop Anki's reviewer through AnkiConnect
                act = b.get("action")
                ok = {"guiCurrentCard", "guiShowAnswer", "guiShowQuestion", "guiAnswerCard", "guiUndo", "guiDeckReview",
                      "guiDeckOverview", "deckNames", "getNumCardsReviewedToday", "setSpecificValueOfCard", "areSuspended", "getDeckStats"}
                if act not in ok:
                    return self.send(400, {"error": "not allowed"})
                try:
                    return self.send(200, {"result": anki(act, **(b.get("params") or {}))})
                except Exception as e:
                    return self.send(200, {"result": None, "error": str(e)})
            if u.path == "/api/disco_beat":     # 🪩 the Disco remote heard a beat (before the delayed music plays) → disco.py over UDP
                import socket
                global BEAT_SOCK
                try: BEAT_SOCK
                except NameError: BEAT_SOCK = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                if b.get("k") in ("m", "s"):    # 🎚 m = 4 levels, one per bulb · 🎨 s = stem show (drums bass vocals other → light knobs)
                    vals = " ".join(f"{max(0.0, min(1.0, float(x))):.3f}" for x in (b.get("v") or [])[:5])
                    BEAT_SOCK.sendto(f"{b['k']} {vals}".encode(), ("127.0.0.1", 50555))
                    return self.send(200, {"ok": True})
                k = "b" if b.get("k") == "b" else "l"
                BEAT_SOCK.sendto(f"{k} {float(b.get('v', 0)):.3f}".encode(), ("127.0.0.1", 50555))
                return self.send(200, {"ok": True})
            if u.path == "/api/pad_music":      # 🎵 the pad reports {playing, title, dj, mode}; reply carries the last remote command
                if "state" in b: PADMU["state"], PADMU["t"] = b.get("state") or {}, time.time()
                if b.get("action") in ("stop", "dj_off", "stop_all", "dj_hype"):     # from Claude / goodnight.ps1 (dj_hype: Alex 11/12 "DJ hype me up")
                    PADMU["seq"] += 1; PADMU["cmd"] = b["action"]; PADMU["vibe"] = b.get("vibe") or ""
                return self.send(200, {"seq": PADMU["seq"], "cmd": PADMU["cmd"], "vibe": PADMU.get("vibe", ""), "state": PADMU["state"], "age": round(time.time() - PADMU["t"], 1) if PADMU["t"] else None})
            if u.path == "/api/disco":          # 🪩 {action: lights_on | lights_off | study | play | pause}
                act = b.get("action")
                if act == "lights_on":
                    (LIGHTS / "stop_disco").unlink(missing_ok=True)
                    if not disco_running():
                        subprocess.Popen([PY313W, str(LIGHTS / "disco.py"), "60"], cwd=str(LIGHTS), creationflags=0x08000000)
                    DISCO["run"], DISCO["run_t"] = True, time.time()
                elif act in ("lights_off", "study"):
                    if disco_running(): (LIGHTS / "stop_disco").touch()       # disco ends on the normal study light by itself
                    elif act == "study": subprocess.Popen([PY313W, str(LIGHTS / "lights.py"), "study"], cwd=str(LIGHTS), creationflags=0x08000000)
                    DISCO["run"], DISCO["run_t"] = False, time.time()
                elif act in ("play", "pause"):
                    DISCO["seq"] += 1; DISCO["cmd"] = act
                return self.send(200, {"ok": True})
            if u.path == "/api/voice_cancel":   # ✖ drawn on the pad while listening = throw away this turn
                urllib.request.urlopen(urllib.request.Request(ALEXA + "/voice_cancel", b"{}", method="POST",
                                       headers={"Content-Type": "application/json"}), timeout=3).read()
                return self.send(200, {"ok": True})
            if u.path == "/api/ptt":            # pad's Ask Jarvis button = the remote's Select (talk / send)
                urllib.request.urlopen(urllib.request.Request(ALEXA + "/ptt", b"{}", method="POST",
                                       headers={"Content-Type": "application/json"}), timeout=3).read()
                (DATA / "pad_last_active").write_text(str(time.time()))
                return self.send(200, {"ok": True})
            if u.path == "/api/prefs":          # 🏷️ save a shared pad pref {k, v} (sticker dock + jobs)
                k = str(b.get("k", ""))
                if k not in PREF_KEYS: return self.send(404, {"error": "unknown pref"})
                f = PREFS_DIR / (k + ".json"); tmp = f.with_suffix(".tmp")
                tmp.write_text(json.dumps(b.get("v"), ensure_ascii=False, indent=1), encoding="utf-8"); os.replace(tmp, f)
                return self.send(200, {"ok": True})
            if u.path == "/api/snapshot":
                save_png(b["png"], DATA / "latest.png")
                state = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "path": b["path"], "page": b["page"],
                         "pages": b.get("pages"), "aspect": b.get("aspect")}
                if b.get("star"):   # ⭐ where Alex drew the star = the spot he's asking about (fractions of the page)
                    state["star"] = b["star"]
                else:               # keep the last star for this page until he moves on
                    try:
                        old = json.loads((DATA / "latest.json").read_text())
                        if old.get("star") and old.get("path") == b["path"]:   # keep the last star (its own page) while in this PDF
                            state["star"] = old["star"]
                    except Exception:
                        pass
                (DATA / "latest.json").write_text(json.dumps(state))
                if b.get("ask"):
                    img = DATA / "asks" / time.strftime("ask_%Y%m%d_%H%M%S.png")
                    save_png(b["png"], img)
                    ev = {"ts": state["ts"], "via": "pad", "image": str(img), "pdf": b["path"], "page": b["page"],
                          "text": b.get("text") or "[Alex tapped Ask Jarvis on the study pad: look at this page]"}
                    if b.get("paste"):   # 📋 Alex 11/9: a picture he pasted into the chat (Ctrl+V)
                        pimg = DATA / "asks" / time.strftime("paste_%Y%m%d_%H%M%S.png")
                        save_png(b["paste"], pimg)
                        ev["pasted_image"] = str(pimg)
                        ev["text"] = ev["text"] + f"  [📋 PASTED PICTURE: {pimg} — look at it, it's what he means]"
                    typed = bool(b.get("text"))   # 💬 typed in the chat panel = he's somewhere quiet/busy: text back only
                    if b.get("remote") and b.get("avatar"):   # away, but the 🤖 avatar is open on the iPad: /say reaches him
                        ev["via"] = "pad-remote"
                        ev["reply_with"] = "Alex has the 🤖 avatar open on the iPad: answer with /say like at home (she talks on the iPad)"
                    elif b.get("remote"):   # Alex is away from home: the home speakers/mic are useless
                        ev["via"] = "pad-remote"
                        ev["reply_with"] = "Alex is AWAY from home (Jarvis Pad over Tailscale): answer with D:/Projects/study-pad/pad_reply.py (shows in the pad's Jarvis panel + read aloud on the iPad), not /say"
                    if b.get("lookup"):   # ❓ circled-? look-up (Alex 11/7): no chat/voice — a 💡 sticky on the page + a notebook one-liner
                        ev["via"] = "pad-lookup"
                        ev["reply_with"] = ("LOOK-UP: do NOT answer in chat or voice (POST :8100/thinking_off). Look at the image (⭐ = his circled ?; follow his arrow/circle/"
                                            "highlight to what he doesn't get). 1) Pin a BABY-MODE 💡 note with SVG diagrams (animate ONLY where motion truly helps: a process/sequence/flow; static diagrams are fine otherwise) + a hook right at the ⭐: python D:/Projects/study-pad/pad_note.py "
                                            "\"💡 <topic>\" <file.html> --path \"<pdf>\" --page <n> --x <star.x+0.02> --y <star.y>. 2) Notebook one-liner: python D:/Projects/study-pad/nb_add.py "
                                            "--path \"<pdf>\" --page <n> --title \"<topic>\" --line \"<one-line gist>\" --note <slug printed by pad_note>. "
                                            "3) Alex LIKES STICKERS when relevant: if he asks 'did I get this right' (comp checks, his written answers), "
                                            "stick ✅ next to each right answer (❌ / 🤔 on wrong ones) + a 💯/🎉 if all right: python D:/Projects/study-pad/pad_sticker.py "
                                            "--path \"<pdf>\" --page <n> check_mark_button:<x>:<y> hundred_points:<x>:<y> (x,y = sticker center, page fractions).")
                    elif b.get("quizreq"):   # 🧠 circled-Q (Alex 11/7): make a quiz on what it points to, pinned right there
                        ev["via"] = "pad-quiz"
                        ev["reply_with"] = ("QUIZ ME: do NOT answer in chat or voice (POST :8100/thinking_off). Look at the image (⭐ = his circled Q; quiz what it points to: "
                                            "the table / circled / highlighted notes next to it). Write 5-8 good questions (his usual quiz JSON, why + hooks) and pin it at the ⭐: "
                                            "python D:/Projects/study-pad/pad_quiz.py <quiz.json> --pin-path \"<pdf>\" --pin-page <n> --pin-x <star.x+0.02> --pin-y <star.y>.")
                    elif b.get("stickerask"):   # 🏷️ sticker job (Alex 11/15): he dropped a dock sticker that has an "Ask Jarvis" message
                        st = b.get("star") or {}
                        em = str(b.get("sticker") or "🏷️")[:60]; msg = str(b.get("stickermsg") or "").strip()[:1000]
                        ev["via"] = "pad-sticker"; ev["sticker"] = em; ev["sticker_msg"] = msg; ev["star"] = st
                        ev["text"] = (f'🏷️ STICKER JOB: Alex dropped {em} on p.{b["page"]} at the ⭐ ({st.get("x")},{st.get("y")}). '
                                      f'His instruction: "{msg}". Do it for what the ⭐ points to and pin the result right there '
                                      f'(pad_note.py / pad_quiz.py / pad_annotate.py / etc.).')
                        ev["reply_with"] = ("STICKER JOB: do NOT answer in chat or voice (POST :8100/thinking_off). Look at the image (⭐ = where he dropped the sticker; "
                                            "the sticker itself stays on the page as a marker). Do exactly what his instruction says for what the ⭐ points to, and PIN the result "
                                            "at the ⭐ like a look-up: a note = python D:/Projects/study-pad/pad_note.py \"<title>\" <file.html> --path \"<pdf>\" --page <n> "
                                            "--x <star.x+0.02> --y <star.y>; a quiz = python D:/Projects/study-pad/pad_quiz.py <quiz.json> --pin-path \"<pdf>\" --pin-page <n> "
                                            "--pin-x <star.x+0.02> --pin-y <star.y>; Anki cards = add them (AnkiConnect) and pin a short 🃏 note at the ⭐ listing them; "
                                            "a diagram = an SVG/HTML note at the ⭐. Notes follow his usual over-the-top note style. 🎞️ Animate ONLY where motion actually helps him remember (a process, sequence, flow, or before→after): SVG <animate>/<animateMotion> or CSS @keyframes. Not every diagram needs it (Alex 11/18): static is fine for words, tables, labels.")
                    elif typed:
                        ev["typed"] = True
                        ev["reply_with"] = "Alex TYPED this in the pad's 💬 chat (lowkey, like texting): reply ONLY with D:/Projects/study-pad/pad_reply.py, no /say, no voice, no filler"
                    with INBOX.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                return self.send(200, {"ok": True})
            return self.send(404, {"error": "not found"})
        except Exception as e:
            return self.send(400, {"error": str(e)})


if __name__ == "__main__":
    print(f"Jarvis Pad on port {PORT}:  iPad -> http://YOUR-PC-TAILSCALE-IP:{PORT}  (or http://YOUR-PC-LAN-IP:{PORT} on home Wi-Fi)")
    threading.Thread(target=watch_voice, daemon=True).start()
    def relink_loop():                                   # keep stickies attached to renamed/moved PDFs (pad_relink.py)
        import pad_relink
        while True:
            try:
                pad_relink.run()
            except Exception as e:  # noqa: BLE001
                print("relink:", e)
            time.sleep(120)
    threading.Thread(target=relink_loop, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
