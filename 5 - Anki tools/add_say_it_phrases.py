"""Say It for SHORT-PHRASE answers (1-5 words): reads the cloze answer aloud the way you'd say it.

Medical shorthand is spoken properly (IgG -> "eye gee G", IL-13 -> "interleukin 13",
FcγRIIB -> "F C gamma R two B", MHC II -> "M H C two", Asn297 -> "asparagine 297"), and words in
pronunciations.json use their phonetic chunks. Adds the same <div class="say"> block as
add_pronunciations.py (skips cards that already have Say It). Scheduling verified per card.

Usage: python add_say_it_phrases.py "deck:HDM::WEEK 03*" [--apply] [--max-words 5]
"""
import base64
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_pronunciations as ap   # noqa: E402  (ac, make_audio, TERMS, SCHED)

GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "κ": "kappa",
         "λ": "lambda", "μ": "mu", "τ": "tau"}
ROMAN = {"I": "one", "II": "two", "III": "three", "IV": "four", "V": "five"}
SAID_AS_WORD = {"AIRE": "air", "BAFF": "baff", "FADD": "fad", "FAS": "fass", "BAX": "backs", "BAK": "back",
                "GATA": "gah-tah", "ICAM": "eye-cam", "VCAM": "vee-cam", "MAdCAM": "mad-cam", "GlyCAM": "gly-cam",
                "Fox": "fox", "Asn": "asparagine", "Ser": "serine", "Thr": "threonine", "Bcl": "B C L",
                "NADPH": "N A D P H", "ITIM": "eye-tim", "ITAM": "eye-tam", "Fas": "fass", "Cbl": "C B L",
                "Notch": "notch", "Rag": "rag", "RAG": "rag", "Lck": "L C K", "Zap": "zap", "ZAP": "zap"}


def spell(tok):
    """Letters spaced out (so the voice says the letters), digits kept: BTK -> 'B T K', CD4 -> 'C D 4'."""
    return re.sub(r"(?<=[A-Za-z])(?=[A-Za-z0-9])|(?<=[0-9])(?=[A-Za-z])", " ", tok)


def speak_token(tok):
    low = tok.lower()
    if low in ap.TERMS:
        return ap.TERMS[low][1]
    for g, w in GREEK.items():
        tok = tok.replace(g, f" {w} ")
    tok = re.sub(r"\s+", " ", tok).strip()
    if " " in tok and not tok.startswith("Fc"):                                           # TNF-α -> TNF + alpha
        return " ".join(speak_token(x.strip("-")) for x in tok.split() if x.strip("-"))
    m = re.fullmatch(r"Ig([AMGDE])(\d?)", tok)
    if m:
        return f"eye gee {m.group(1)} {m.group(2)}".strip()
    m = re.fullmatch(r"IL-?(\d*[A-Z]?)", tok)
    if m:
        return f"interleukin {m.group(1)}".strip()
    m = re.fullmatch(r"IFN-?\s*(\w*)", tok)
    if m:
        return f"interferon {m.group(1)}".strip()
    if tok.endswith("L") and len(tok) > 2 and re.fullmatch(r"[A-Z][A-Za-z0-9]*L", tok):   # CD40L, FasL
        return speak_token(tok[:-1]) + " ligand"
    m = re.fullmatch(r"([A-Za-z]+)-([a-z])", tok)                                      # Cbl-b
    if m and m.group(1) in SAID_AS_WORD:
        return f"{SAID_AS_WORD[m.group(1)]} {m.group(2).upper()}"
    m = re.fullmatch(r"([A-Za-z]+)-?(\d+)", tok)                                        # Asn297, ICAM-1, Notch1
    if m and m.group(1) in SAID_AS_WORD:
        return f"{SAID_AS_WORD[m.group(1)]} {m.group(2)}"
    if tok in SAID_AS_WORD:
        return SAID_AS_WORD[tok]
    if tok in ROMAN:
        return ROMAN[tok]
    if tok.startswith("Fc"):                                                            # FcγRIIB, FcεRI, FcRn
        out = ["F C"]
        for part in tok[2:].split():
            if part in GREEK.values():
                out.append(part)
                continue
            m = re.fullmatch(r"R(IV|I{1,3})?([A-Za-z]?)", part)
            out.append(" ".join(x for x in ["R", ROMAN.get(m.group(1) or "", ""), (m.group(2) or "").upper()] if x)
                       if m else spell(part))
        return " ".join(out)
    m = re.fullmatch(r"([A-Z]{2,6})-(\d+)", tok)                                         # CTLA-4, LFA-1
    if m and m.group(1) not in SAID_AS_WORD:
        return f"{spell(m.group(1))} {m.group(2)}"
    if re.fullmatch(r"[A-Z]{2,5}\d*[A-Za-z]?|[A-Z]+\d+[A-Z]*|[A-Z]-\d+", tok):         # BTK, CD4, CD79A, B-1
        return spell(tok.replace("-", " "))
    if re.fullmatch(r"[A-Z][a-z]?[A-Z][A-Za-z0-9]*", tok):                              # mixed-case shorthand
        return spell(tok)
    return tok


def speak(phrase):
    p = phrase.replace("+", " plus ").replace("&", " and ").replace("→", " to ").replace("/", " or ")
    p = re.sub(r"[()\[\],;:]", " , ", p)
    out = []
    for tok in re.findall(r"[^\s,]+|,", p):
        out.append("," if tok == "," else speak_token(tok.strip(".")))
    return re.sub(r"\s*,\s*(,\s*)*", ", ", " ".join(out)).strip(" ,")


def guide(phrase):
    """What's shown next to 🔊: the phrase, with hard words swapped for their stress guide."""
    def sub(m):
        w = m.group(0)
        return ap.TERMS[w.lower()][0] if w.lower() in ap.TERMS else w
    return re.sub(r"[A-Za-z][A-Za-z\-]+", sub, phrase)


def main():
    query = sys.argv[1] if len(sys.argv) > 1 else '"deck:HDM::WEEK 03*"'
    apply = "--apply" in sys.argv
    max_words = int(sys.argv[sys.argv.index("--max-words") + 1]) if "--max-words" in sys.argv else 5
    notes = ap.ac("notesInfo", notes=ap.ac("findNotes", query=query))
    plan = []
    for n in notes:
        f = n["fields"]
        if "Text" not in f or "Extra" not in f or "say_" in f["Extra"]["value"]:
            continue
        answers = [re.sub(r"<[^>]+>|&nbsp;", " ", a).strip()
                   for a in re.findall(r"\{\{c\d+::(.*?)(?:::.*?)?\}\}", f["Text"]["value"], re.S)]
        answers = [re.sub(r"\s+", " ", a) for a in answers if a]
        phrase = "; ".join(dict.fromkeys(answers))
        if not phrase or len(phrase.split()) > max_words:
            continue
        plan.append((n, phrase, speak(phrase), guide(phrase)))
    print(f"{len(plan)} cards get phrase Say It")
    random.seed(3)
    for _, ph, sp, gd in random.sample(plan, min(30, len(plan))):
        print(f"  {ph!r:34} -> voice: {sp!r:44} shown: {gd}")
    if not apply:
        print("(dry run: add --apply)")
        return
    made, updates = {}, []
    for i, (n, ph, sp, gd) in enumerate(plan, 1):
        fname = "say_p_" + hashlib.md5(sp.encode()).hexdigest()[:10] + ".mp3"
        if sp not in made:
            data = ap.make_audio(fname, sp)
            ap.ac("storeMediaFile", filename=fname, data=base64.b64encode(data).decode())
            made[sp] = fname
        block = f'<div class="say">🔊 <b>{gd}</b> [sound:{made[sp]}]</div>'
        updates.append((n, {"Extra": block + n["fields"]["Extra"]["value"]}))
        if i % 50 == 0:
            print(f"  {i}/{len(plan)}", flush=True)
    from anki_batch import apply   # one save at the end: Anki redraws once
    apply(updates)
    print(f"done: {len(plan)} cards, {len(made)} audio clips, scheduling unchanged on all")


if __name__ == "__main__":
    main()
