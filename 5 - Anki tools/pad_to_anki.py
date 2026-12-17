"""Turn a lecture's Jarvis Pad kit into Anki cards, so the pad pass doubles as the first Anki pass.  Claude, 2026-10-24

Per chunk, GPT-6.1 Sol (OpenRouter) gets the chunk text + the pad's 🧸 vocab, 🧠 competency checks, ⚡ one-liners and
📝 chunk quiz, and returns Anki notes following Alex's deck spec (hdm/general/Anki_deck_building_spec9.md):
cloze-first, one fact per card, ⚡ Quick take first in Extra, duplicates merged, a few HIGHER-ORDER cards added
(mechanisms, what-if, comparisons, vignettes) for what the first-pass slides skimmed. Each note lists which pad
questions it covers, so pad_to_anki_schedule.py can start the ones he already got right as reviewed.
Notes go live into Anki (AnkiConnect) under CVP::WEEK NN::<lecture>::NN <chunk>, SUSPENDED like every deck.

  python pad_to_anki.py "<lecture folder>" "<prefix>" "<short name>" "<deck name>"
"""
import base64
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf
import requests

import make_pad_kit as kit
from oneshot_openrouter import KEY, MODEL, figure

PAD = Path(r"D:\Projects\study-pad")
CLOZE, BASIC = "CVP Cloze", "CVP Basic"


def anki(action, **params):
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765", json.dumps({"action": action, "version": 6, "params": params}).encode()), timeout=120))
    if r.get("error"):
        raise RuntimeError(f"{action}: {r['error']}")
    return r["result"]


def ensure_models():
    have = anki("modelNames")
    for name, src, fields in ((CLOZE, "HDM TBL-10 Cloze", ["Text", "Extra"]), (BASIC, "HDM TBL-10 Basic", ["Front", "Back", "Extra"])):
        if name in have:
            continue
        css = anki("modelStyling", modelName=src)["css"]
        t = anki("modelTemplates", modelName=src)
        anki("createModel", modelName=name, inOrderFields=fields, css=css, isCloze=name == CLOZE,
             cardTemplates=[{"Name": k, "Front": v["Front"], "Back": v["Back"]} for k, v in t.items()])


SPEC = """You are building Anki cards for a 1st-year osteopathic medical student from ONE chunk of a lecture. He just did these pad
quizzes on the chunk; your cards must cover everything they test (so his pad pass counts as his first Anki pass) and add what a
first pass skims. Rules (his deck spec):
- ~65% CLOZE, ~25% BASIC. One fact per card; no "list all" cards; split lists into separately numbered clozes.
- Keep unclozed context meaningful. Cloze the term he must PRODUCE, not filler words.
- SHORT ANSWERS (Alex 2026-11-01: "I like short phrases if not one or two words; clozes are awesome"): a cloze deletion is 1-4
  words (put abbreviations/synonyms OUTSIDE the cloze, e.g. "{{c1::tissue factor}} (TF; factor III)"). A BASIC back is 1-5 words,
  never a sentence; every explanation goes in "extra". Prefer cloze whenever the fact fits one.
- Merge duplicates: the vocab, one-liners and competency checks often test the same fact; make ONE card for it.
- Do not card the story/mascot scaffolding; card the medicine (put a hook in Extra if useful).
- Add 2-4 HIGHER-ORDER cards per chunk (tag "higher-order"): mechanism chains, "what happens if X fails", comparisons,
  short clinical vignettes (Basic). Base them ONLY on the chunk text and the lecture's learning objectives.
- Keep the deck's own chunk-quiz vignettes as BASIC cards (question → short answer; the why goes in extra).
- Target 12-22 notes for the chunk. Fewer, sharper cards beat more.
- Every note's "extra" STARTS with: ⚡ <b>Quick take:</b> 1-2 short sentences, plain words, 1-3 emoji anchors, the answer term in
  <b>bold</b>, explaining WHY or how to picture it (not restating the front). Add a real mnemonic only if one exists.
- "slide": the lecture slide number whose figure best teaches this card (from the 🖼️ Slide N lines in the chunk), or null.
- "look": if slide is set, 3-8 words on what to look at in that figure.
- "covers": ids of the pad questions this card teaches (from the list below), e.g. ["v3","ol1","ck2","cq1"]. Every pad id should
  be covered by some card.
Return ONLY JSON: {"notes":[{"type":"cloze","text":"... {{c1::...}} ...","extra":"...","slide":12,"look":"...","covers":["ol1"],"tags":[]},
{"type":"basic","front":"...","back":"...","extra":"...","slide":null,"look":"","covers":["cq2"],"tags":["clinical-vignette"]}]}"""


def build_chunk(n, text, pad_items, objectives):
    lines = "\n".join(f"{i}: {s}" for i, s in pad_items)
    msg = f"{SPEC}\n\nLEARNING OBJECTIVES:\n{objectives}\n\nPAD QUESTIONS (id: question → answer):\n{lines}\n\nCHUNK {n} TEXT:\n{text[:12000]}"
    for _ in range(2):
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=900, headers={"Authorization": f"Bearer {KEY}"},
                              json={"model": MODEL, "max_tokens": 16000, "response_format": {"type": "json_object"},
                                    "messages": [{"role": "user", "content": msg}]})
            j = r.json()
            txt = j["choices"][0]["message"]["content"]
            return n, json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]["notes"], j.get("usage", {}).get("cost", 0)
        except Exception as e:  # noqa: BLE001
            err = e
    print(f"Ch{n} failed: {err}")
    return n, [], 0


def main(folder, prefix, name, deck):
    lec = Path(folder)
    md = (lec / "build" / f"{prefix}.md").read_text(encoding="utf-8")
    src_pdf = next(p for p in lec.glob("*.pdf") if "ai slides" not in p.name)
    doc = pymupdf.open(src_pdf)
    objectives = ""
    for p in doc:
        if re.search(r"(?i)objective", p.get_text()):
            objectives = p.get_text(); break
    if (lec / "objectives.txt").exists():
        objectives = (lec / "objectives.txt").read_text(encoding="utf-8")
    ch, total = kit.chunks(md)
    slug = re.sub(r"\W+", "_", prefix).strip("_")
    titles = dict(re.findall(r"^## 🎉 Chunk (\d+) of \d+:?\s*(.*)$", md, re.M))
    jobs = []
    for n, text in sorted(ch.items()):
        items = []
        for kind, tag in (("vocab", "v"), ("checks", "ck"), ("olq", "ol"), ("cq", "cq")):
            f = PAD / "data/quizzes" / f"quiz_{slug}_c{n}_{kind}.json"
            if f.exists():
                for i, it in enumerate(json.loads(f.read_text(encoding="utf-8"))["items"], 1):
                    items.append((f"{tag}{i}", re.sub(r"<[^>]+>", "", it["q"]) + " → " + it["choices"][it["a"]]))
        jobs.append((n, text, items, objectives))
    cache = lec / "build" / f"{prefix} anki raw.json"     # AI output is kept, so a retry never pays twice
    if cache.exists():
        res = [tuple(x) for x in json.loads(cache.read_text(encoding="utf-8"))]
    else:
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(lambda a: build_chunk(*a), jobs))
        cache.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    ensure_models()
    cost, mapping, notes_out, pics = 0, {}, [], 0
    for n, notes, c in sorted(res):
        cost += c or 0
        sub = f"{deck}::{n:02d} " + re.sub(r"[*:🎉]", "", titles.get(str(n), f"Chunk {n}")).strip()[:60]
        anki("createDeck", deck=sub)
        for k, nt in enumerate(notes, 1):
            extra = nt.get("extra", "")
            s = nt.get("slide")
            if isinstance(s, int) and 1 <= s <= len(doc):
                img, _ = figure(doc, s)
                fn = f"cvp_{slug}_s{s:02d}.jpg"
                anki("storeMediaFile", filename=fn, data=base64.b64encode(img).decode())
                extra += f'<div class="figure"><b>Look for:</b> {nt.get("look", "")}<br><img src="{fn}"><div class="src">Lecture slide {s}</div></div>'
                pics += 1
            tags = ["CVP", slug.upper(), f"{slug.upper()}::{n:02d}", "pad-kit"] + [t.replace(" ", "-") for t in nt.get("tags", [])]
            if nt.get("type") == "basic":
                fields = {"Front": nt.get("front", ""), "Back": nt.get("back", ""), "Extra": extra}; model = BASIC
            else:
                if "{{c" not in nt.get("text", ""):
                    continue
                fields = {"Text": nt["text"], "Extra": extra}; model = CLOZE
            notes_out.append({"deckName": sub, "modelName": model, "fields": fields, "tags": tags, "options": {"allowDuplicate": False}})
            mapping.setdefault(n, []).append(nt.get("covers", []))
    can = anki("canAddNotes", notes=notes_out)             # one duplicate would make Anki reject the whole batch
    keep = [i for i, c in enumerate(can) if c]
    if len(keep) < len(notes_out):
        print(f"skipped {len(notes_out) - len(keep)} duplicate note(s)")
    ids = [None] * len(notes_out)
    if keep:
        for i, nid in zip(keep, anki("addNotes", notes=[notes_out[i] for i in keep])):
            ids[i] = nid
    ok = [i for i in ids if i]
    cards = anki("findCards", query=f'"deck:{deck}"')
    anki("suspend", cards=cards)                          # ships suspended, like every deck (spec)
    # remember which pad questions each note covers -> pad_to_anki_schedule.py
    covers = []
    k = 0
    for n in sorted(mapping):
        for cv in mapping[n]:
            nid = ids[k] if k < len(ids) else None; k += 1
            if nid:
                covers.append({"note": nid, "chunk": n, "covers": cv})
    (lec / "build" / f"{prefix} anki map.json").write_text(json.dumps({"deck": deck, "slug": slug, "notes": covers}, indent=1), encoding="utf-8")
    types = {"cloze": sum(1 for x in notes_out if x["modelName"] == CLOZE), "basic": sum(1 for x in notes_out if x["modelName"] == BASIC)}
    ho = sum(1 for x in notes_out if "higher-order" in x["tags"])
    print(f"{len(ok)} notes added ({types}), {ho} higher-order, {pics} with figures, {len(cards)} cards (suspended), cost ${cost:.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
