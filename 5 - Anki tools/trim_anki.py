"""Keep only the best ~100 cards of a lecture's Anki deck (Alex 2026-10-24: "otherwise I just won't do it").  Claude

GPT-6.1 Sol ranks the lecture's notes against its learning objectives and picks the set to keep (<= CAP cards; Image
Occlusion notes are exempt and always kept). The rest are NOT deleted: they move to CVP::WEEK NN::_cut extras::<lecture>,
stay suspended, and are dropped from the pad-unlock map so pad_to_anki_schedule.py never unsuspends them.

  python trim_anki.py "<lecture folder>" "<prefix>" "<deck name>" [cap=100]
"""
import json
import re
import sys
from pathlib import Path

import requests

from oneshot_openrouter import KEY, MODEL
from pad_to_anki import anki


def main(folder, prefix, deck, cap=100):
    cap = int(cap)
    lec = Path(folder)
    nids = anki("findNotes", query=f'"deck:{deck}"')
    info = anki("notesInfo", notes=nids)
    cards_per = {n["noteId"]: len(n["cards"]) for n in info}
    io = [n["noteId"] for n in info if "Occlusion" in n["modelName"]]
    rest = [n for n in info if n["noteId"] not in io]
    total = sum(cards_per[n["noteId"]] for n in rest)
    if total <= cap:
        print(f"{deck}: {total} cards, nothing to trim"); return
    obj = (lec / "objectives.txt").read_text(encoding="utf-8") if (lec / "objectives.txt").exists() else ""
    if not obj:
        src = next(p for p in lec.glob("*.pdf") if "ai slides" not in p.name)
        import pymupdf
        for p in pymupdf.open(src):
            if re.search(r"(?i)objective", p.get_text()):
                obj = p.get_text(); break
    def short(n):
        f = n["fields"]
        t = f.get("Text", f.get("Front", {})).get("value", "") if "Text" in f else f["Front"]["value"] + " → " + f["Back"]["value"]
        t = re.sub(r"<[^>]+>", " ", t)
        return f'{n["noteId"]} [{cards_per[n["noteId"]]} card(s){", higher-order" if "higher-order" in n["tags"] else ""}; {next((t2 for t2 in n["tags"] if "::" in t2), "")}] {" ".join(t.split())[:220]}'
    listing = "\n".join(short(n) for n in rest)
    prompt = (f"A 1st-year medical student will only do about {cap} Anki cards for this lecture. From the notes below, choose the set to KEEP "
              f"so the total card count (shown per note) is at most {cap}. Keep what is most likely tested: facts named in the learning objectives, "
              "mechanisms, clinical correlations, and 1-3 higher-order/vignette cards per chunk. Cut near-duplicates, trivial vocabulary definitions, "
              "story trivia, and low-yield details. Spread the kept cards across chunks roughly by importance (no chunk left empty).\n"
              f"Return ONLY JSON: {{\"keep\": [note ids]}}\n\nLEARNING OBJECTIVES:\n{obj}\n\nNOTES (id [cards; tags] text):\n{listing}")
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=900, headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": MODEL, "max_tokens": 8000, "response_format": {"type": "json_object"}, "messages": [{"role": "user", "content": prompt}]})
    j = r.json()
    txt = j["choices"][0]["message"]["content"]
    keep = {int(x) for x in json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]["keep"]} & set(cards_per)
    kept = [n for n in rest if n["noteId"] in keep]
    while sum(cards_per[n["noteId"]] for n in kept) > cap:      # model overshot: drop from the end of its list
        kept.pop()
    keep = {n["noteId"] for n in kept} | set(io)
    cut = [n for n in nids if n not in keep]
    lecture = deck.split("::")[-1]
    extras = deck.rsplit("::", 1)[0] + f"::_cut extras::{lecture}"
    anki("createDeck", deck=extras)
    cut_cards = anki("findCards", query=" OR ".join(f"nid:{n}" for n in cut)) if cut else []
    if cut_cards:
        anki("changeDeck", cards=cut_cards, deck=extras)
        anki("suspend", cards=cut_cards)
    mp_file = lec / "build" / f"{prefix} anki map.json"
    mp = json.loads(mp_file.read_text(encoding="utf-8"))
    mp["cut"] = sorted(set(mp.get("cut", [])) | set(cut))
    mp["notes"] = [x for x in mp["notes"] if x["note"] not in set(cut)]
    mp_file.write_text(json.dumps(mp, indent=1), encoding="utf-8")
    kc = sum(cards_per[n] for n in keep)
    print(f"{lecture}: kept {len(keep)} notes / {kc} cards, moved {len(cut)} notes ({len(cut_cards)} cards) to _cut extras, cost ${j.get('usage', {}).get('cost', 0):.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
