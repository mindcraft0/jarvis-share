"""🎯 Label Hunt -> Anki image occlusion (Alex 2026-10-25: "the Anki I actually keep up with should just be the high-yield").  Claude

Every taped label on the pad (redbox_tape.py) becomes a cloze on a native image-occlusion note, one note per figure.
  - HIGH-YIELD cards go to  <deck>::<NN chunk>::🎯 Label Hunt  (the chunk the picture sits in on the pad).
    Red-box lectures: every red box is high-yield (the teacher said so). AI-picked lectures (--pick): GPT-6.1 Sol keeps
    the top `cap` labels by learning objective.
  - The rest go to  <week>::_cut extras::<lecture>::🎯 Label Hunt  and stay suspended (the pad still shows them all).
Everything ships suspended; pad_to_anki_schedule.py unlocks high-yield cards from your Label Hunt answers
(first-try right -> due in 1-3 days, miss -> new). Re-running skips figures that already have a note.

  python io_to_anki.py "<lecture folder>" "<prefix>" "<deck>" [--cap=25]
"""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf
import requests

from make_pad_kit import chunks, spots
from oneshot_openrouter import KEY, MODEL
from pad_to_anki import anki
from redbox_tape import objectives

PAD = Path(r"D:\Projects\study-pad")
SEM = Path(r"C:\Users\YOU\Desktop\OMS semester 1")
IO_MODEL = "Alex Native Image Occlusion"


def rank(labels, obj, cap):
    """Keep the `cap` most testable labels (by learning objective). labels: [(key, text)] -> set of keys."""
    listing = "\n".join(f"{k}: {t}" for k, t in labels)
    prompt = (f"A 1st-year medical student will only keep about {cap} picture-label flashcards for this lecture. From the labels below "
              "(structures he must name on an anatomy/physiology figure), choose the most testable ones using the learning objectives: "
              "structures named in the objectives, clinically important ones, classic exam IDs. Skip near-duplicates (the same structure "
              f"in two figures: keep the clearest once). Return ONLY JSON: {{\"keep\": [keys]}}\n\nLEARNING OBJECTIVES:\n{obj[:6000]}\n\nLABELS:\n{listing}")
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=600, headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": MODEL, "max_tokens": 4000, "response_format": {"type": "json_object"},
                            "messages": [{"role": "user", "content": prompt}]})
    j = r.json()
    if "choices" not in j:
        raise SystemExit(f"OpenRouter error: {str(j)[:400]}")
    txt = j["choices"][0]["message"]["content"]
    keep = [str(k) for k in json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]["keep"]]
    print(f"high-yield picked: {len(keep[:cap])} of {len(labels)}, cost ${j.get('usage', {}).get('cost', 0):.3f}")
    return set(keep[:cap])


def main(folder, prefix, deck, cap=25):
    lec = Path(folder).resolve()
    ai_pdf = next(lec.glob("*ai slides (one-shot, dark, with writing space).pdf"))
    ai = pymupdf.open(ai_pdf)
    padpath = "CVP (cardio)/" + ai_pdf.relative_to(SEM / "cvp").as_posix()
    slug = re.sub(r"\W+", "_", prefix).strip("_")
    pick = (lec / "build" / f"{prefix} picked labels.json").exists()
    _, total = chunks((lec / "build" / f"{prefix}.md").read_text(encoding="utf-8"))
    starts = {n: spots(ai, n, total)[0] for n in range(1, total + 1)}
    subdecks = {int(re.match(r"(\d+)", d.rsplit("::", 1)[1]).group(1)): d for d in anki("deckNames")
                if d.startswith(deck + "::") and d.count("::") == deck.count("::") + 1 and re.match(r"\d+ ", d.rsplit("::", 1)[1])}

    figs = []                                   # one per picture that has tapes: page, bbox, tapes, quiz items by tape
    for page in range(1, len(ai) + 1):
        key = hashlib.md5(f"{padpath}|{page}".encode()).hexdigest()[:16] + ".json"
        f = PAD / "data" / "ink" / key
        tapes = [s for s in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else []) if s.get("by") == "jarvis" and s.get("box")]
        if not tapes:
            continue
        qf = PAD / "data" / "quizzes" / f"io_{slug}_p{page}.json"
        items = {it["tape"]: it for it in json.loads(qf.read_text(encoding="utf-8"))["items"]} if qf.exists() else {}
        W, H = ai[page - 1].rect.width, ai[page - 1].rect.height
        for info in ai[page - 1].get_image_info():
            bb = pymupdf.Rect(info["bbox"])
            mine = [t for t in tapes if bb.contains(pymupdf.Point((t["box"][0] + t["box"][2]) / 2 * W, (t["box"][1] + t["box"][3]) / 2 * H))]
            if mine:
                figs.append({"page": page, "bb": bb, "W": W, "H": H, "tapes": mine, "items": items})

    every = [(f"p{f['page']}#{t['n']}", f"{t['ans']} (slide {t['slide']})") for f in figs for t in f["tapes"] if t.get("ans")]
    hy = {k for k, _ in every} if not pick else rank(every, objectives(lec, pymupdf.open(next(p for p in lec.glob("*.pdf") if "ai slides" not in p.name))), int(cap))

    have = anki("findNotes", query=f'"note:{IO_MODEL}" tag:label-hunt tag:{slug.upper()}')
    done_imgs = {n["fields"]["Image"]["value"] for n in anki("notesInfo", notes=have)} if have else set()
    lecture = deck.rsplit("::", 1)[1]
    extras = deck.rsplit("::", 1)[0] + f"::_cut extras::{lecture}::🎯 Label Hunt"
    mp_file = lec / "build" / f"{prefix} io map.json"
    mp = json.loads(mp_file.read_text(encoding="utf-8")) if mp_file.exists() else {"slug": slug, "quizzes": {}}
    anki("createDeck", deck=extras)
    made = hy_cards = 0
    for j, f in enumerate(figs, 1):
        page, bb = f["page"], f["bb"]
        fn = f"cvp_{slug}_io_p{page:02d}_{j}.jpg"
        if f'<img src="{fn}">' in done_imgs:
            continue
        z = 1400 / bb.width
        anki("storeMediaFile", filename=fn, data=base64.b64encode(ai[page - 1].get_pixmap(matrix=pymupdf.Matrix(z, z), clip=bb).tobytes("jpeg", jpg_quality=85)).decode())
        occ, comments, back = [], [], []
        for c, t in enumerate(f["tapes"], 1):
            x0, y0, x1, y1 = t["box"][0] * f["W"], t["box"][1] * f["H"], t["box"][2] * f["W"], t["box"][3] * f["H"]
            occ.append(f"{{{{c{c}::image-occlusion:rect:left={(x0 - bb.x0) / bb.width:.8f}:top={(y0 - bb.y0) / bb.height:.8f}"
                       f":width={(x1 - x0) / bb.width:.8f}:height={(y1 - y0) / bb.height:.8f}:oi=1}}}}")
            comments.append(f"c{c}: {t['ans']}")
            it = f["items"].get(t["n"], {})
            if it.get("why") or it.get("baby"):
                back.append(f"<b>{t['ans']}</b>: {it.get('why', '')}" + (f"<br>👶 {it['baby']}" if it.get("baby") else ""))
        chunk = max((n for n, st in starts.items() if st <= (page, round(bb.y0 / f["H"], 3))), default=1)
        nid = anki("addNote", note={"deckName": extras, "modelName": IO_MODEL, "tags": ["CVP", slug.upper(), f"{slug.upper()}::{chunk:02d}", "label-hunt", "image-occlusion"],
                                    "fields": {"Occlusion": "<br>".join(occ), "Image": f'<img src="{fn}">',
                                               "Header": f"🎯 Label Hunt · {lecture}<div class=\"instruction\">Name the label under the mask.</div>",
                                               "Back Extra": "<br><br>".join(back) + f'<div class="source">AI slides p{page} · lecture slide {f["tapes"][0]["slide"]}</div>',
                                               "Comments": " | ".join(comments)},
                                    "options": {"allowDuplicate": True}})
        made += 1
        cards = anki("cardsInfo", cards=anki("findCards", query=f"nid:{nid}"))
        by_ord = {cd["ord"] + 1: cd["cardId"] for cd in cards}
        anki("suspend", cards=list(by_ord.values()))
        target = f"{subdecks.get(chunk, deck)}::🎯 Label Hunt"
        keep = [by_ord[c] for c, t in enumerate(f["tapes"], 1) if f"p{page}#{t['n']}" in hy and c in by_ord]
        if keep:
            anki("createDeck", deck=target)
            anki("changeDeck", cards=keep, deck=target)
            hy_cards += len(keep)
        q = mp["quizzes"].setdefault(f"io_{slug}_p{page}.json", {})
        for c, t in enumerate(f["tapes"], 1):
            if c in by_ord:
                q[str(t["n"])] = {"card": by_ord[c], "hy": f"p{page}#{t['n']}" in hy}
    mp_file.write_text(json.dumps(mp, indent=1), encoding="utf-8")
    total_cards = sum(len(f["tapes"]) for f in figs)
    print(f"{made} new IO notes ({total_cards} labels): {hy_cards} high-yield in the chunk decks, the rest suspended in _cut extras")
    try:                                         # 📚 default organisation (Alex 2026-11-01): every chunk sorted into its pad-quiz subdecks
        import anki_by_quiz
        anki_by_quiz.main(str(lec), prefix)
    except Exception as e:
        print("anki_by_quiz skipped:", e)


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    cap = next((x.split("=", 1)[1] for x in sys.argv if x.startswith("--cap=")), 25)
    main(*a[:3], cap=cap)
