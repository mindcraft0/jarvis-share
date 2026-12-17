"""Auto-🩹 tape + 🎯 Label Hunt for Jarvis Pad (Alex 2026-10-24: a red box around a label = "I might test this").  Claude

Finds red rectangles (vector drawings) on the original lecture slides, follows each slide figure into the AI-slide PDF
(figures appear there in order, cropped by oneshot_openrouter.figure_clip), and writes a numbered box-tape over each
boxed label into the pad ink files. GPT-6.1 Sol reads what each box says (the labels are inside the picture, not text)
and writes 3 look-alike distractors, so each taped figure gets a 🎯 Label Hunt post-it: multiple-choice image occlusion
right on the page (pad.html, quiz kind "io"). Re-running replaces only Jarvis's auto tapes ("by":"jarvis") and this
lecture's Label Hunt post-its; your own ink and marks stay.

  python redbox_tape.py "<lecture folder>" "<prefix>" [--dry] [--pick] [--also="<other pad path of the same PDF>"]
  --pick: no red boxes in this lecture; the AI picks must-know picture labels from the learning objectives.
"""
import base64
import hashlib
import io
import json
import re
import shutil
import sys
import time
from pathlib import Path

import pymupdf
import requests
from PIL import Image, ImageDraw, ImageFont

from oneshot_openrouter import KEY, MODEL, figure_clip

PAD = Path(r"D:\Projects\study-pad")
SEM = Path(r"C:\Users\YOU\Desktop\OMS semester 1")

LABEL_PROMPT = (
    "These are lecture slides from a 1st-year medical school cardiology course. The teacher drew RED BOXES around labels in the "
    "figures that students must know (likely exam material). Each red box is tagged with a yellow id like 'B1', 'B2'. For EVERY id, "
    "read exactly what the boxed label says (fix obvious typos; if a box surrounds a structure instead of words, name the structure). "
    "Give 3 distractors: other real structures of the same kind that a student could confuse with it, ideally ones visible in the "
    "same figure or taught in this lecture, never synonyms of the answer. 'why': one short line on why it matters (what it does, "
    "or what it becomes after birth). Return ONLY JSON: "
    '{"boxes":[{"slide":4,"id":"B1","label":"","distractors":["","",""],"why":""}]}')


def red_boxes(page):
    """Red-outlined rectangles: stroke clearly red, not huge, bigger than a dot."""
    pr = page.rect; out = []
    for d in page.get_drawings():
        c = d.get("color")
        if not c or not (c[0] > 0.7 and c[1] < 0.35 and c[2] < 0.35):
            continue
        r = d["rect"]
        if r.width < 0.4 * pr.width and r.height < 0.4 * pr.height and r.width > 8 and r.height > 6:
            out.append(r)
    keep = []                                   # drop duplicates (pptx often draws a box twice)
    for r in sorted(out, key=lambda r: (r.y0, r.x0)):
        if not any(abs(r.x0 - k.x0) < 3 and abs(r.y0 - k.y0) < 3 and abs(r.x1 - k.x1) < 3 and abs(r.y1 - k.y1) < 3 for k in keep):
            keep.append(r)
    return keep


PICK_PROMPT = (
    "These are lecture slides from a 1st-year medical school cardiology course. This teacher does NOT mark high-yield labels, so you "
    "pick them. Each yellow tag (B1, B2, ...) sits next to a candidate text label found inside a figure. Using the LEARNING OBJECTIVES "
    "below, choose the labels a student must be able to identify on an exam (named structures, vessels, valves, chambers, layers; "
    "NOT titles, captions, credits, letters, numbers, or plain sentences). Pick at most 6 per slide, fewer is fine, none if nothing "
    "is worth testing. A label printed on 2-3 lines has one tag per line: list ALL its tags in 'ids' (e.g. [\"B3\",\"B4\"]) so the "
    "whole label gets covered. For each pick: the exact full label text, 3 distractors (other real structures of the same kind, "
    "ideally visible in the same figure, never synonyms), and 'why' (one short line: what it does or why it matters). Return ONLY JSON: "
    '{"boxes":[{"slide":4,"ids":["B1"],"label":"","distractors":["","",""],"why":""}]}\n\nLEARNING OBJECTIVES:\n')


def label_candidates(page):
    """Text labels inside a slide's pictures (they're pixels, not text): dark-on-light word blobs merged into lines."""
    import cv2
    import numpy as np
    pr = page.rect; out = []
    words = [pymupdf.Rect(w[:4]) for w in page.get_text("words")]
    for info in page.get_image_info():
        ib = pymupdf.Rect(info["bbox"]) & pr
        if not 0.04 * pr.get_area() < ib.get_area() < 0.85 * pr.get_area():
            continue
        z = 4.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=ib)
        g = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].mean(axis=2).astype(np.uint8)
        ink = (g < 100).astype(np.uint8) * 255
        blob = cv2.dilate(ink, cv2.getStructuringElement(cv2.MORPH_RECT, (int(3.2 * z), int(0.6 * z))))   # letters -> words -> one line
        n, _, st, _ = cv2.connectedComponentsWithStats(blob)
        for x, y, w, h, area in st[1:]:
            hp, wp = h / z, w / z                                   # size in slide points
            if not (4 <= hp <= 16 and 10 <= wp <= 160 and wp > 1.6 * hp):
                continue
            fill = ink[y:y + h, x:x + w].mean() / 255               # text is ~15-45% ink; solid shapes and photos aren't
            if not 0.08 < fill < 0.55:
                continue
            r = pymupdf.Rect(ib.x0 + x / z - 1, ib.y0 + y / z - 1, ib.x0 + (x + w) / z + 1, ib.y0 + (y + h) / z + 1)
            if not any(r.intersects(wr) for wr in words):         # real slide text (titles, bullets) isn't a picture label
                out.append(r)
    merged = True                               # words -> whole label: same line close together
    while merged:
        merged = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                a, b = out[i], out[j]
                same_line = abs((a.y0 + a.y1) - (b.y0 + b.y1)) / 2 < 3 and max(a.x0, b.x0) - min(a.x1, b.x1) < 6
                if same_line:                   # stacked lines of one label are grouped by the AI ("ids"), not here
                    out[i] = a | b; out.pop(j); merged = True; break
            if merged:
                break
    out = [r for r in out if r.width < 0.35 * pr.width and r.height < 0.12 * pr.height]
    return sorted(out, key=lambda r: (round(r.y0 / 6), r.x0))[:40]


def fragment(r, text, lines=1):
    """True when a picked box is far too small for its label (the finder caught one letter of rotated or odd text)."""
    long_side, line_h = max(r.width, r.height), min(r.width, r.height) / max(1, lines)
    chars = len(re.sub(r"\(.*?\)", "", text).strip()) / max(1, lines)       # letters per printed line
    return chars >= 4 and long_side < 0.35 * chars * line_h            # real text is ~0.5 x height per letter


def repair(page, r, text, lines=1):
    """A fragment box caught part of a label: look around it for the whole word, flat or sideways (Alex 2026-10-25:
    "what if the ones you took out were important?"). Returns the fixed Rect, or None (-> review list)."""
    import cv2
    import numpy as np
    letters = max(4, len(re.sub(r"\(.*?\)", "", text).strip()) / max(1, lines))
    h = min(r.width, r.height) / max(1, lines)
    reach = letters * h * 0.8                                          # the rest of the word can't be farther than this
    win = pymupdf.Rect(r.x0 - reach, r.y0 - reach, r.x1 + reach, r.y1 + reach) & page.rect
    z = 4.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=win)
    g = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].mean(axis=2).astype(np.uint8)
    ink = (g < 100).astype(np.uint8) * 255
    want = 0.5 * letters * h                                           # expected length of the label along its line
    best = None
    for kx, ky in ((int(3.2 * z), int(0.6 * z)), (int(0.6 * z), int(3.2 * z))):   # flat words, then sideways words
        blob = cv2.dilate(ink, cv2.getStructuringElement(cv2.MORPH_RECT, (kx, ky)))
        _, _, st, _ = cv2.connectedComponentsWithStats(blob)
        for x, y, w, hh, _ in st[1:]:
            c = pymupdf.Rect(win.x0 + x / z - 1, win.y0 + y / z - 1, win.x0 + (x + w) / z + 1, win.y0 + (y + hh) / z + 1)
            if not c.intersects(r):
                continue
            along, across = max(c.width, c.height), min(c.width, c.height)
            shape = along / max(across, 1) / letters                       # a word is ~0.5 letter-heights long per letter
            if lines == 1 and 0.3 <= shape <= 0.9 and 4 <= across <= 16:   # judged by its own height: works sideways too
                score = -along                                                 # the biggest word-shaped blob = the whole label
                if best is None or score < best[0]:
                    best = (score, c)
    if best and not fragment(best[1], text, lines):
        return best[1]                                                  # a whole word-shaped blob (e.g. sideways "Aorta")
    # the label's other word(s) sit beside it or on the line above/below ("Systemic / arteries"): grow word by word
    soft = (g < 160).astype(np.uint8) * 255                          # small label text is often grey: be generous here
    blob = cv2.dilate(soft, cv2.getStructuringElement(cv2.MORPH_RECT, (int(2.2 * z), int(0.6 * z))))
    _, _, st, _ = cv2.connectedComponentsWithStats(blob)
    words = [pymupdf.Rect(win.x0 + x / z, win.y0 + y / z, win.x0 + (x + w) / z, win.y0 + (y + hh) / z)
             for x, y, w, hh, _ in st[1:] if 0.55 * h <= hh / z <= 1.8 * h]  # text-height blobs only (no artwork, no thin lines)
    # a label printed on 2-3 lines is one block once its lines are smeared together (lines of one label sit close)
    blk = cv2.dilate(soft, cv2.getStructuringElement(cv2.MORPH_RECT, (int(3.2 * z), int(1.4 * z))))
    _, _, bst, _ = cv2.connectedComponentsWithStats(blk)
    for x, y, w, hh, _ in bst[1:]:
        c = pymupdf.Rect(win.x0 + x / z, win.y0 + y / z, win.x0 + (x + w) / z, win.y0 + (y + hh) / z)
        if c.contains(pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)) and c.height < 4.5 * h and c.width < 0.35 * page.rect.width:
            inside = [wd for wd in words if c.contains(wd)]
            ys = sorted({round(((wd.y0 + wd.y1) / 2) / (0.6 * h)) for wd in inside})
            line_h = c.height / max(1, len(ys))
            ink_letters = sum(wd.width for wd in inside) / (0.5 * line_h)   # roughly how many letters the block holds
            if not fragment(c, text, max(1, len(ys))) and ink_letters <= 1.6 * len(text):   # not two labels glued together
                return c
    box, rows = r, 1                                                     # rows = printed lines in the box so far
    for _ in range(6):
        if not fragment(box, text, rows):
            return box if sum(w.width for w in words if box.contains(w)) / (0.5 * box.height / rows) <= 1.6 * len(text) else None
        same = [w for w in words if not box.contains(w) and abs((w.y0 + w.y1) - (box.y1 - (box.height / rows) + box.y1)) / 2 < 0.5 * h
                and max(w.x0, box.x0) - min(w.x1, box.x1) < 1.2 * h]                                        # beside the last line
        stack = [w for w in words if not box.contains(w) and max(w.y0, box.y0) - min(w.y1, box.y1) < 0.8 * h
                 and min(w.x1, box.x1) - max(w.x0, box.x0) > 0 and w not in same]                          # line above/below
        if not (same or stack):
            return None
        pick = min(same or stack, key=lambda w: abs(w.x0 - box.x0) + abs(w.y0 - box.y0))   # finish the line before adding a new one
        rows += pick in stack
        box = box | pick
    return None if fragment(box, text, rows) else box


def read_labels(src, slides, cache, finder=red_boxes, prompt=LABEL_PROMPT):
    """{(slide, box#): {label, distractors, why}} via one vision call per lecture; cached so reruns are free."""
    if not cache.exists():
        content = [{"type": "text", "text": prompt}]
        try:
            font = ImageFont.truetype("arialbd.ttf", 22)
        except OSError:
            font = ImageFont.load_default()
        for s in sorted(set(slides)):
            page = src[s - 1]; boxes = finder(page)
            if not boxes:
                continue
            z = 1600 / page.rect.width
            im = Image.open(io.BytesIO(page.get_pixmap(matrix=pymupdf.Matrix(z, z)).tobytes("png"))).convert("RGB")
            dr = ImageDraw.Draw(im)
            for k, r in enumerate(boxes, 1):
                if finder is not red_boxes:
                    dr.rectangle([r.x0 * z, r.y0 * z, r.x1 * z, r.y1 * z], outline=(255, 140, 0), width=2)
                x, y = r.x1 * z + 3, r.y0 * z - 2
                dr.rectangle([x, y, x + 34, y + 26], fill=(255, 230, 0)); dr.text((x + 3, y + 1), f"B{k}", fill=(0, 0, 0), font=font)
            buf = io.BytesIO(); im.save(buf, "JPEG", quality=85)
            content += [{"type": "text", "text": f"Slide {s} (boxes B1-B{len(boxes)}):"},
                        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}}]
        r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=900, headers={"Authorization": f"Bearer {KEY}"},
                          json={"model": MODEL, "max_tokens": 24000, "response_format": {"type": "json_object"},
                                "messages": [{"role": "user", "content": content}]})
        j = r.json()
        if "choices" not in j:
            raise SystemExit(f"OpenRouter error: {str(j)[:400]}")
        txt = j["choices"][0]["message"]["content"]
        print(f"labels read, cost ${j.get('usage', {}).get('cost', 0):.3f}")
        out = {}
        for b in json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]["boxes"]:
            ids = [int(str(x).lstrip("Bb")) for x in (b.get("ids") or [b.get("id")]) if str(x).lstrip("Bb").isdigit()]
            if ids:
                out[f"{int(b['slide'])}:{ids[0]}"] = {**{k: b.get(k) for k in ("label", "distractors", "why")}, "parts": ids}
        cache.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return {tuple(map(int, k.split(":"))): v for k, v in json.loads(cache.read_text(encoding="utf-8")).items()}


def objectives(lec, src):
    if (lec / "objectives.txt").exists():
        return (lec / "objectives.txt").read_text(encoding="utf-8")
    return next((p.get_text() for p in src if re.search(r"(?i)objective", p.get_text())), "")


def main(folder, prefix, dry=False, pick=False, also=()):
    """pick=True: the teacher drew no red boxes, so the AI picks must-know picture labels from the learning objectives.
    also: other pad paths showing the same PDF (e.g. the GoodNotes copy) that get the same tapes + post-its."""
    lec = Path(folder).resolve()
    pdfs = [p for p in lec.glob("*.pdf") if "ai slides" not in p.name]
    src = pymupdf.open(next((p for p in pdfs if "ref from" in p.name), pdfs[0]))   # same source the slide maker used
    ai_pdf = next(lec.glob("*ai slides (one-shot, dark, with writing space).pdf"))
    ai = pymupdf.open(ai_pdf)
    html = (lec / "build" / f"{prefix}.html").read_text(encoding="utf-8")
    slides = [int(n) for n in re.findall(r"<figure[^>]*>.*?(?:slide|Slide)\s*(\d+)", html, re.S)]
    placed = []                                 # (ai page index, image bbox) in document order
    for i, pg in enumerate(ai):
        for info in sorted(pg.get_image_info(), key=lambda x: (x["bbox"][1], x["bbox"][0])):
            b = pymupdf.Rect(info["bbox"])
            if b.width > 80:
                placed.append((i, b))
    if len(slides) != len(placed):
        print(f"WARNING: {len(slides)} figures in html vs {len(placed)} images in PDF; mapping by order anyway")
    padpath = "CVP (cardio)/" + ai_pdf.relative_to(SEM / "cvp").as_posix()
    finder = label_candidates if pick else red_boxes
    labels = read_labels(src, slides, lec / "build" / f"{prefix} {'picked' if pick else 'red box'} labels.json", finder,
                         PICK_PROMPT + objectives(lec, src)[:6000] if pick else LABEL_PROMPT)
    man = lec / "build" / f"{prefix} figures.json"   # the exact crop each picture got when the deck was built
    crops = {int(k): pymupdf.Rect(v) for k, v in json.loads(man.read_text(encoding="utf-8")).items()} if man.exists() else {}
    tapes, figs, log = {}, {}, []               # ai page -> tape strokes / [(image bbox, slide)]
    count = {}                                  # tape numbers per page; a skipped label keeps its number so ids never shift
    review = []                                 # labels the AI chose that couldn't be taped cleanly -> a list to fix by hand
    for (pi, bb), s in zip(placed, slides):
        boxes = finder(src[s - 1])
        if pick:                                # only the labels the AI chose (all lines of each); the rest stay visible
            def whole(k):
                u = None
                for i in labels[(s, k)].get("parts", [k]):
                    if 0 < i <= len(boxes):
                        u = boxes[i - 1] if u is None else u | boxes[i - 1]
                return u
            boxes = [whole(k) if (s, k) in labels else None for k in range(1, len(boxes) + 1)]
        if not any(boxes):
            continue
        figs.setdefault(pi + 1, []).append((bb, s))
        clip = crops.get(s) or figure_clip(src, s)[2]
        W, H = ai[pi].rect.width, ai[pi].rect.height
        sx, sy = bb.width / clip.width, bb.height / clip.height
        for k, r in enumerate(boxes, 1):
            if r is None or not clip.intersects(r):
                continue
            r = r & clip
            ans = (labels.get((s, k)) or {}).get("label") or ""
            count[pi + 1] = n = count.get(pi + 1, 0) + 1
            nl = len(labels[(s, k)].get("parts", [1])) if pick else 1
            if pick and fragment(r, ans, nl):
                fixed = repair(src[s - 1], r, ans, nl)
                if fixed is None:                                   # repair() already checked the size line by line
                    log.append(f"REVIEW (s{s} B{k}, AI page {pi + 1}): could not find all of '{ans}', left untaped")
                    review.append(f"AI slides page {pi + 1} (lecture slide {s}): '{ans}'"); continue
                log.append(f"repaired (s{s} B{k}): '{ans}' now fully covered")
                r = fixed & clip
            px, py = (-4.0, -1.5) if pick else (1.5, 1.5)   # red box: tape inside so the red outline still hints; picked label: overlap it
            x0, y0 = bb.x0 + (r.x0 - clip.x0 + px) * sx, bb.y0 + (r.y0 - clip.y0 + py) * sy
            x1, y1 = bb.x0 + (r.x1 - clip.x0 - px) * sx, bb.y0 + (r.y1 - clip.y0 - py) * sy
            tapes.setdefault(pi + 1, [])
            yc = round((y0 + y1) / 2 / H, 5)
            tapes[pi + 1].append({"t": "tape", "c": "#f2a65a", "w": round((y1 - y0) / W * 1000, 2), "a": 1, "by": "jarvis",
                                  "box": [round(x0 / W, 5), round(y0 / H, 5), round(x1 / W, 5), round(y1 / H, 5)],
                                  "n": n, "ans": ans[:80], "slide": s, "k": k,
                                  "p": [[round(x0 / W, 5), yc, 0.5], [round(x1 / W, 5), yc, 0.5]]})
            log.append(f"p{pi + 1} #{n} (slide {s} B{k}): {ans}")
    print("\n".join(log)); print(f"{sum(map(len, tapes.values()))} tapes on {len(tapes)} pages  ->  {padpath}")
    rv = lec / "build" / f"{prefix} label review.txt"
    if review:
        rv.write_text("Label Hunt: labels the AI picked that I could not tape cleanly (tape them by hand with 🩹, or ask Jarvis):\n"
                      + "\n".join(review) + "\n", encoding="utf-8")
    elif rv.exists() and not dry:
        rv.unlink()

    # 🎯 Label Hunt: one quiz + post-it per taped page. Item = "What's under tape #n?" with the label + 3 look-alikes.
    slug = re.sub(r"\W+", "_", prefix).strip("_")
    short = re.sub(r"(?i)^cvp\s*", "", prefix).upper()
    quizzes, marks = {}, {}
    for page, ts in tapes.items():
        items = []
        for t in ts:
            lab = labels.get((t["slide"], t["k"])) or {}
            wrong = [d for d in (lab.get("distractors") or []) if d and d.lower() != t["ans"].lower()][:3]
            if not t["ans"] or len(wrong) < 3:
                continue
            items.append({"q": "What's under the glowing tape?", "choices": [t["ans"]] + wrong, "a": 0,
                          "why": lab.get("why") or "", "tape": t["n"], "page": page})
        if not items:
            continue
        fn = f"io_{slug}_p{page}.json"
        quizzes[fn] = {"title": f"🎯 {short} Label Hunt p{page}", "type": "io", "page": page, "pdf": padpath, "items": items}   # pdf: add_traps.py shows the picture
        bb = figs[page][0][0]; Wp, Hp = ai[page - 1].rect.width, ai[page - 1].rect.height
        x = 0.72 if bb.x1 / Wp < 0.70 else max(0.02, bb.x1 / Wp - 0.15)   # writing strip if free, else the picture's corner
        marks[page] = {"t": "quiz", "kind": "io", "file": fn, "label": f"{len(items)} {'must-know' if pick else 'red-box'} labels", "x": x,
                       "y": round(max(0.02, bb.y0 / Hp), 3), "w": 0.14}
    print(f"🎯 {len(quizzes)} Label Hunt quizzes, {sum(len(q['items']) for q in quizzes.values())} questions")
    if dry:
        for q in list(quizzes.values())[:2]:
            print(json.dumps(q, ensure_ascii=False)[:700])
        return

    bak = PAD / "data" / f"backup-{time.strftime('%Y%m%d-%H%M')}-before-redbox"
    bak.mkdir(exist_ok=True)
    for fn, q in quizzes.items():
        qf = PAD / "data" / "quizzes" / fn
        if qf.exists():                         # keep 👶 baby + 🪤 traps from add_traps.py when the answer didn't change
            old = {it["choices"][it["a"]]: it for it in json.loads(qf.read_text(encoding="utf-8")).get("items", [])}
            for it in q["items"]:
                o = old.get(it["choices"][0])
                if o and o.get("baby") and sorted(o["choices"]) == sorted(it["choices"]):
                    it["choices"], it["a"], it["baby"], it["traps"] = o["choices"], o["a"], o["baby"], o.get("traps")
        qf.write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
    for page, pp in ((pg, pp) for pp in (padpath, *also) for pg in range(1, len(ai) + 1)):
        key = hashlib.md5(f"{pp}|{page}".encode()).hexdigest()[:16] + ".json"
        mf, f = PAD / "data" / "marks" / key, PAD / "data" / "ink" / key
        old = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
        new = [m for m in old if not str(m.get("file", "")).startswith(f"io_{slug}_")] + ([marks[page]] if page in marks else [])
        if new != old:
            if mf.exists():
                shutil.copy2(mf, bak / ("marks-" + key))
            mf.write_text(json.dumps(new))      # ASCII (json.dumps default): pad_annotate reads cp1252
        old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        new = [s for s in old if s.get("by") != "jarvis"] + tapes.get(page, [])
        if new != old:
            if f.exists():
                shutil.copy2(f, bak / ("ink-" + key))
            f.write_text(json.dumps(new))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(*a, dry="--dry" in sys.argv, pick="--pick" in sys.argv,
         also=[x.split("=", 1)[1] for x in sys.argv if x.startswith("--also=")])
