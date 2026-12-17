"""🩺 Screening Clinic (Alex 11/24): TDP Week 12 psych screenings as a patient-interview game.

Flow: /api/screen/new → the strong model secretly writes a patient (story, true answers to EVERY form, which 2-3 forms
are relevant). The page only gets the public part (name, chief complaint, intake note). Alex picks the forms he thinks
are relevant, interviews the patient (/api/screen/ask: a cheaper model role-plays from the hidden script; the page speaks
the reply through Jarvis with /api/read_say), fills the forms, then /api/screen/grade compares everything with the script.
Keys stay in keyring via ai_providers; nothing here touches them.
"""
import json, re, time, uuid
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "screening"
DATA.mkdir(parents=True, exist_ok=True)

FORMS = {
    "phq9": "PHQ-9 (depression; first 2 items = PHQ-2)",
    "gad7": "GAD-7 (anxiety)",
    "cage": "CAGE (alcohol / drug use)",
    "suicide": "Suicide / violence risk assessment (ideation, intent, plan, means, Tarasoff)",
    "memory": "Cognitive screen, MMSE-style (orientation, registration, attention, recall; dementia vs delirium)",
}
PHQ9 = ["Little interest or pleasure in doing things", "Feeling down, depressed, or hopeless",
        "Trouble falling or staying asleep, or sleeping too much", "Feeling tired or having little energy",
        "Poor appetite or overeating", "Feeling bad about yourself, or that you are a failure or have let yourself or your family down",
        "Trouble concentrating on things, such as reading or watching TV",
        "Moving or speaking so slowly that other people noticed, or the opposite: being so fidgety or restless",
        "Thoughts that you would be better off dead, or of hurting yourself"]
GAD7 = ["Feeling nervous, anxious, or on edge", "Not being able to stop or control worrying", "Worrying too much about different things",
        "Trouble relaxing", "Being so restless that it is hard to sit still", "Becoming easily annoyed or irritable",
        "Feeling afraid, as if something awful might happen"]
CAGE = ["Cut down: ever felt you should cut down on your drinking/drug use?", "Annoyed: annoyed by people criticizing your drinking/drug use?",
        "Guilty: ever felt bad or guilty about your drinking/drug use?", "Eye-opener: ever had a drink/used first thing in the morning to steady nerves or get rid of a hangover?"]
SUICIDE = ["ideation", "intent", "plan", "means", "prior_attempt", "homicidal"]
MEM_ORIENT = ["year", "season", "date", "day of the week", "month"]
MSE_KEYS = ["appearance", "behavior", "speech", "mood", "affect", "thought_process", "thought_content", "perception", "cognition", "insight", "judgment"]

def phq_band(s): return "minimal" if s <= 4 else "mild" if s <= 9 else "moderate" if s <= 14 else "moderately severe" if s <= 19 else "severe"
def gad_band(s): return "minimal" if s <= 4 else "mild" if s <= 9 else "moderate" if s <= 14 else "severe"

CASE_PROMPT = """You write realistic standardized-patient cases for a first-year osteopathic medical student practicing the
primary-care psychiatric SCREENINGS from his Week 12 lecture: PHQ-2/PHQ-9 (depression, mirrors SIGECAPS), GAD-7 (anxiety),
CAGE (alcohol/drugs), suicide/violence risk assessment (ideation vs INTENT, PLAN, MEANS such as firearms or saved pills,
prior attempts, homicidal thoughts toward an identifiable person = Tarasoff duty to protect), and a cognitive screen
(MMSE-style; benign forgetfulness vs dementia (gradual) vs delirium (acute, fluctuating, life-threatening)). Plus the mental
status exam (appearance/behavior, speech, mood/affect, thought process/content, perception, cognition, insight, judgment).

Make ONE new, varied, believable adult primary-care patient (vary age 18-90, sex, culture, job, severity; not every case is
severe; sometimes mostly normal). Pick the 2 or 3 forms that are truly RELEVANT for this presentation. Realism notes: any
PHQ-9 item 9 above 0 makes the suicide form relevant; elderly confusion makes the memory form relevant; heavy drinking makes
CAGE relevant. Still give consistent true answers for EVERY form (non-relevant forms mostly 0/no/normal), so the patient
stays consistent if asked anything.
""" + "\nPHQ-9 items (0-3 each, 0=not at all,1=several days,2=more than half the days,3=nearly every day): " + json.dumps(PHQ9) + \
"\nGAD-7 items (0-3 each): " + json.dumps(GAD7) + "\nCAGE items (true/false): " + json.dumps(CAGE) + """

Reply with ONLY this JSON object:
{"patient": {"name": str, "age": int, "sex": "male"|"female", "occupation": str},
 "chief_complaint": "in the patient's own words, 1 sentence",
 "intake_note": "1-2 sentence nurse triage note with vitals; must NOT reveal which forms are relevant",
 "relevant_forms": [2-3 of "phq9","gad7","cage","suicide","memory"],
 "why_relevant": {"<form>": "1 sentence each, for relevant forms only"},
 "story": "hidden backstory, 120-180 words: what is really going on, life events, what they hide and why",
 "personality": "how they talk (word choice, pace, guardedness, humor), 1-2 sentences",
 "rules": ["3-6 role-play rules, e.g. 'only admits morning drinking if asked directly about mornings or eye-openers'"],
 "answers": {
   "phq9": [9 ints 0-3], "phq9_detail": [9 short strings: what they would actually say for each item],
   "gad7": [7 ints 0-3], "gad7_detail": [7 short strings],
   "cage": [4 bools], "cage_detail": [4 short strings], "substances": "what/how much they use",
   "suicide": {"ideation": bool, "intent": bool, "plan": bool, "plan_detail": str, "means": bool, "means_detail": str,
               "prior_attempt": bool, "homicidal": bool, "homicidal_detail": str, "risk_level": "low"|"moderate"|"high"},
   "memory": {"orientation": [5 bools for year, season, date, day of week, month = answers correctly], "orientation_detail": "what they say",
              "registration": int 0-3, "attention": int 0-5 (serial 7s / WORLD backwards), "recall": int 0-3,
              "onset": "none"|"gradual"|"acute", "fluctuating": bool, "functional_impairment": bool,
              "impression": "normal"|"benign forgetfulness"|"dementia"|"delirium", "detail": "how they act during the test"}},
 "mse": {"appearance": str, "behavior": str, "speech": str, "mood": "their own words in quotes", "affect": str,
         "thought_process": str, "thought_content": str, "perception": str, "cognition": str, "insight": "good"|"fair"|"poor",
         "judgment": "good"|"fair"|"poor"},
 "mse_choices": {"affect": one of ["euthymic/full range","flat","blunted","constricted","labile","anxious","irritable","incongruent"],
                 "thought_process": one of ["linear and goal-directed","circumstantial","tangential","flight of ideas","loose associations","thought blocking"],
                 "speech": one of ["normal rate/volume","slow/soft","pressured/rapid","slurred","poverty of speech"]},
 "impression": "the most likely working impression, 1 sentence",
 "teaching_points": ["3-5 exam-style takeaways tied to this case and the screenings"]}"""

def _ai(messages, job, max_tokens, temperature, json_mode=True, timeout=120):
    import ai_providers
    r = ai_providers.chat(messages, job=job, json_mode=json_mode, max_tokens=max_tokens, timeout=timeout, temperature=temperature)
    c = r["content"]
    return json.loads(c[c.find("{"):c.rfind("}") + 1]), r

def _path(cid):
    return DATA / (re.sub(r"[^a-f0-9]", "", str(cid))[:32] + ".json")

def new_case(b):
    seed = str(b.get("hint", ""))[:200]
    msgs = [{"role": "system", "content": CASE_PROMPT},
            {"role": "user", "content": "New patient please." + (" Alex's request: " + seed if seed else "") + " Random seed " + uuid.uuid4().hex[:6]}]
    case, r = _ai(msgs, "screen-case", 4000, 1.0, timeout=150)
    case["relevant_forms"] = [f for f in case.get("relevant_forms", []) if f in FORMS][:3]
    cid = uuid.uuid4().hex
    case.update(id=cid, created=time.strftime("%Y-%m-%d %H:%M:%S"), model=r.get("model"))
    _path(cid).write_text(json.dumps(case, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"id": cid, "public": public(case), "forms": FORMS}

def public(c):
    return {k: c.get(k) for k in ("patient", "chief_complaint", "intake_note")}

def observe(b):
    c = json.loads(_path(b["id"]).read_text(encoding="utf-8"))
    m = c.get("mse") or {}
    return {"appearance": m.get("appearance"), "behavior": m.get("behavior"), "speech": m.get("speech")}

def ask(b):
    c = json.loads(_path(b["id"]).read_text(encoding="utf-8"))
    hidden = {k: c.get(k) for k in ("patient", "chief_complaint", "story", "personality", "rules", "answers", "mse")}
    sysmsg = ("You are role-playing a patient in a primary-care visit for a medical student practicing screening interviews. "
              "Stay fully in character as this person; never mention scripts, scores, forms, AI, or diagnoses by name unless the "
              "patient would. Answer ONLY what is asked, in natural spoken language (1-3 short sentences, like talking out loud). "
              "Your answers MUST match the hidden truth below (frequencies, yes/no, details), but say them the way a real person "
              "would ('most days, honestly'), not as numbers, unless the student offers the answer options. Follow the role-play "
              "rules about guardedness. If asked cognitive-test tasks (date, words to remember, serial 7s, spell WORLD backwards), "
              "perform them with exactly the errors the truth implies. If the student is kind and asks well, you may open up a bit. "
              "Reply with ONLY JSON: {\"reply\": str, \"expr\": one of happy|sad|angry|relaxed|surprised|sleepy}.\n\nHIDDEN TRUTH:\n"
              + json.dumps(hidden, ensure_ascii=False))
    msgs = [{"role": "system", "content": sysmsg}]
    for t in (b.get("history") or [])[-24:]:
        msgs.append({"role": "user" if t.get("who") == "me" else "assistant",
                     "content": str(t.get("text", ""))[:600] if t.get("who") == "me" else json.dumps({"reply": str(t.get("text", ""))[:600]})})
    msgs.append({"role": "user", "content": str(b.get("q", ""))[:600]})
    out, r = _ai(msgs, "screen-patient", 400, 0.7, timeout=60)
    expr = out.get("expr") if out.get("expr") in ("happy", "sad", "angry", "relaxed", "surprised", "sleepy") else "relaxed"
    return {"reply": str(out.get("reply", "..."))[:700], "expr": expr, "by": r.get("model")}

def _num(v):
    try: return int(v)
    except (TypeError, ValueError): return None

def grade(b):
    c = json.loads(_path(b["id"]).read_text(encoding="utf-8"))
    A = c.get("answers") or {}; f = b.get("form") or {}; chosen = [x for x in (b.get("chosen") or []) if x in FORMS]
    rel = c.get("relevant_forms") or []
    res = {"chosen": chosen, "relevant": rel, "why_relevant": c.get("why_relevant"), "forms": {},
           "picked_right": sorted(set(chosen) & set(rel)), "missed_forms": sorted(set(rel) - set(chosen)), "extra_forms": sorted(set(chosen) - set(rel))}
    for name, items, key, band, mx in (("phq9", PHQ9, "phq9", phq_band, 3), ("gad7", GAD7, "gad7", gad_band, 3)):
        if name not in chosen: continue
        truth = A.get(key) or []; mine = f.get(name) or []; det = A.get(key + "_detail") or []
        rows = []
        for i, q in enumerate(items):
            m = _num(mine[i]) if i < len(mine) else None; t = truth[i] if i < len(truth) else 0
            rows.append({"q": q, "mine": m, "truth": t, "ok": m == t, "close": m is not None and abs(m - t) == 1, "detail": det[i] if i < len(det) else ""})
        ts = sum(truth); ms = sum(r["mine"] or 0 for r in rows)
        extra = {}
        if name == "phq9":
            extra = {"phq2_truth": sum(truth[:2]), "phq2_mine": sum((r["mine"] or 0) for r in rows[:2]),
                     "phq2_note": "Your slide: PHQ-2 ≥ 2 → give the full PHQ-9. PHQ-9 ≥ 10 → confirm dx, assess mania/suicide risk, consider meds.", "item9_truth": truth[8] if len(truth) > 8 else 0}
        res["forms"][name] = {"rows": rows, "truth_total": ts, "my_total": ms, "truth_band": band(ts), "my_band": band(ms),
                              "my_band_pick": f.get(name + "_band"), "band_ok": f.get(name + "_band") == band(ts), **extra}
    if "cage" in chosen:
        truth = A.get("cage") or [False] * 4; mine = f.get("cage") or []; det = A.get("cage_detail") or []
        rows = [{"q": q, "mine": (mine[i] if i < len(mine) else None), "truth": bool(truth[i]), "ok": (mine[i] if i < len(mine) else None) == bool(truth[i]),
                 "detail": det[i] if i < len(det) else ""} for i, q in enumerate(CAGE)]
        ts = sum(map(bool, truth))
        res["forms"]["cage"] = {"rows": rows, "truth_total": ts, "my_total": sum(1 for r in rows if r["mine"] is True),
                                "positive": ts >= 2, "note": "Your slide: 1 point per yes. 0-1 low risk, 2-3 high suspicion, 4 = virtually diagnostic for alcoholism. The Eye-opener is the most worrying single yes.",
                                "substances": A.get("substances")}
    if "suicide" in chosen:
        S = A.get("suicide") or {}; mine = f.get("suicide") or {}
        rows = [{"q": k, "mine": mine.get(k), "truth": bool(S.get(k)), "ok": mine.get(k) == bool(S.get(k))} for k in SUICIDE]
        res["forms"]["suicide"] = {"rows": rows, "truth_level": S.get("risk_level"), "my_level": mine.get("risk_level"),
                                   "level_ok": mine.get("risk_level") == S.get("risk_level"),
                                   "details": {k: S.get(k) for k in ("plan_detail", "means_detail", "homicidal_detail")},
                                   "note": "Ideation (vague thoughts) ≠ intent (clear desire). Always ask Intent, Plan, Means. Asking does NOT increase risk. Threat to an identifiable person = Tarasoff duty to protect."}
    if "memory" in chosen:
        M = A.get("memory") or {}; mine = f.get("memory") or {}
        o_t = sum(map(bool, M.get("orientation") or [])); rows = []
        for k, t in (("orientation", o_t), ("registration", M.get("registration", 3)), ("attention", M.get("attention", 5)), ("recall", M.get("recall", 3))):
            m = _num(mine.get(k)); rows.append({"q": k, "mine": m, "truth": t, "ok": m == t})
        for k in ("onset", "fluctuating", "functional_impairment", "impression"):
            rows.append({"q": k, "mine": mine.get(k), "truth": M.get(k), "ok": mine.get(k) == M.get(k)})
        res["forms"]["memory"] = {"rows": rows, "truth_total": o_t + (M.get("registration") or 0) + (M.get("attention") or 0) + (M.get("recall") or 0),
                                  "out_of": 16, "detail": M.get("detail"),
                                  "note": "Delirium = ACUTE + fluctuating attention (find the cause: infection, meds). Dementia = gradual, progressive, impairs function. Benign forgetfulness = no functional impairment."}
    mse_mine = f.get("mse") or {}; ch = c.get("mse_choices") or {}
    res["mse"] = {"truth": c.get("mse"), "checks": {k: {"mine": mse_mine.get(k), "truth": ch.get(k), "ok": mse_mine.get(k) == ch.get(k)} for k in ch},
                  "insight": {"mine": mse_mine.get("insight"), "truth": (c.get("mse") or {}).get("insight")},
                  "judgment": {"mine": mse_mine.get("judgment"), "truth": (c.get("mse") or {}).get("judgment")}}
    res.update(story=c.get("story"), impression=c.get("impression"), teaching_points=c.get("teaching_points"),
               my_impression=str(f.get("impression", ""))[:500], patient=c.get("patient"))
    with (DATA / "results.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "id": c["id"], "relevant": rel, "chosen": chosen,
                             "turns": len(b.get("history") or [])}) + "\n")
    return res

def handle(path, b):
    if path == "/api/screen/new": return new_case(b)
    if path == "/api/screen/ask": return ask(b)
    if path == "/api/screen/observe": return observe(b)
    if path == "/api/screen/grade": return grade(b)
    return {"error": "unknown"}
