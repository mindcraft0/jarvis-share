"""Alex's per-chunk Jarvis Pad kit for an OpenRouter one-shot deck.  Claude, 2026-10-24

Per chunk, in his order: 🧸 vocab quiz (from the deck's vocab table, built locally) → 🧠 competency-check quiz →
⚡ one-liners note + quiz → 📝 the deck's own chunk quiz (answers from its 🔑 answer key). Only the competency checks
and one-liners need an AI to turn them into multiple choice: one OpenRouter call per lecture (GPT-6.1 Sol).
Pins go on the pages of the dark pad PDF where each section is. Re-running replaces this lecture's pins.

  python make_pad_kit.py "<lecture folder>" "<prefix e.g. cvp tbl 1>" "<short name e.g. CVP TBL-1>"
"""
import hashlib
import json
import random
import re
import sys
from pathlib import Path

import pymupdf
import requests

from oneshot_openrouter import KEY, MODEL

PAD = Path(r"D:\Projects\study-pad")
HDM = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
LINK = "CVP (cardio)"                                    # junction inside hdm/ -> ../cvp
def pad_rel(pdf):                                        # path the pad uses; hdm/ has junctions "CVP (cardio)" -> ../cvp, "PHASE", "Med Span"
    r = Path(pdf).resolve().relative_to(HDM.parent).as_posix()
    return LINK + r[3:] if r.startswith("cvp/") else r


def chunks(md):
    parts = re.split(r"^## 🎉 Chunk (\d+) of (\d+)[^\n]*\n", md, flags=re.M)
    out = {}
    for i in range(1, len(parts) - 2, 3):
        out[int(parts[i])] = parts[i + 2]
    return out, int(parts[2]) if len(parts) > 2 else 0


def vocab(text):
    m = re.search(r"Tiny vocabulary key[^\n]*\n(?:[ \t]*\n)*((?:\|.*\n)+)", text)
    rows = []
    for line in (m.group(1).splitlines() if m else []):
        cells = [c.strip(" *") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and not set(cells[0]) <= set("-: ") and cells[0].lower() not in ("word", "term"):
            rows.append((cells[0], cells[1]))
    return rows


def mcq(q, right, wrong, why, rnd):
    ch = [right] + list(wrong)
    rnd.shuffle(ch)
    return {"q": q, "choices": ch, "a": ch.index(right), "why": why}


def vocab_quiz(rows, rnd):
    if len(rows) < 4:
        return []
    items = [mcq(f"<b>{w}</b> =", d, rnd.sample([dd for ww, dd in rows if ww != w], 3), f"{w}: {d}", rnd) for w, d in rows]
    items += [mcq(f"Which word means: <i>{d}</i>?", w, rnd.sample([ww for ww, _ in rows if ww != w], 3), f"{w}: {d}", rnd) for w, d in rnd.sample(rows, min(3, len(rows)))]
    return items


def section(text, head):
    m = re.search(rf"^###[^\n]*{head}[^\n]*\n(.*?)(?=^#{{2,3}} |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def chunk_quiz(text, n, key):
    body = section(text, rf"Chunk {n} quiz")
    qs = re.split(r"^\s*\**(\d+)[\.\)]\**\s+", body, flags=re.M)
    items = []
    for i in range(1, len(qs) - 1, 2):
        block = qs[i + 1]
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        first = next((j for j, l in enumerate(lines) if re.match(r"^(?:[-*•]\s+)?\**[A-D][\.\)]", l)), len(lines))
        stem = re.sub(r"^\*+|\*+$", "", " ".join(lines[:first])).strip()   # only the lines BEFORE choice A (the last
        # question used to swallow what follows the quiz: "```text ✨ 3 / 8 complete! ...``` ---", Alex 2026-10-26)
        ch = [re.sub(r"^(?:[-*•]\s+)?\**[A-D][\.\)]\**\s*", "", l).strip() for l in lines if re.match(r"^(?:[-*•]\s+)?\**[A-D][\.\)]", l)][:4]
        k = key.get((n, int(qs[i])))
        if len(ch) == 4 and k:
            items.append({"q": stem, "choices": ch, "a": "ABCD".index(k[0]), "why": k[1]})
    return items


def answer_key(md):
    out, cur = {}, None
    for line in md[md.find("Answer key"):].splitlines():
        h = re.match(r"^#+\s*Chunk (\d+)", line)
        if h:
            cur = int(h.group(1)); continue
        a = re.match(r"^\s*(\d+)[\.\)]\s*\**([A-D])\**\s*[—–:-]*\s*(.*)", line)
        if a and cur:
            out[(cur, int(a.group(1)))] = (a.group(2), a.group(3).strip())
            continue
        t = re.match(r"^\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*\**([A-D])\**\s*\|\s*(.*?)\s*\|?\s*$", line)   # table form (ILS-3, 2026-11-02): | chunk | q | **B** | why |
        if t:
            out[(int(t.group(1)), int(t.group(2)))] = (t.group(3), t.group(4).strip())
    return out


def ai_mcqs(per_chunk):
    prompt = ("For each chunk below, turn every COMPETENCY CHECK prompt into one clear multiple-choice question, and write one quick "
              "multiple-choice question per ONE-LINER. Base answers ONLY on the chunk text given. First-order, plain words, 4 choices, "
              "vary the correct position, one short 'why'. Return ONLY JSON: {\"chunks\": [{\"n\": 1, \"checks\": [{\"q\":\"\",\"choices\":[\"\",\"\",\"\",\"\"],\"a\":0,\"why\":\"\"}], "
              "\"oneliners\": [same shape]}]}\n\n")
    body = "".join(f"=== CHUNK {n}\nCOMPETENCY CHECKS:\n" + "\n".join(f"- {c}" for c in d["checks"]) + "\nONE-LINERS:\n" + "\n".join(f"- {o}" for o in d["ol"])
                   + "\nCHUNK TEXT:\n" + d["text"][:7000] + "\n\n" for n, d in per_chunk.items())
    if __import__("os").environ.get("KIT_VIA_ROUTER"):          # 11/17: OpenRouter out of credits -> free-first provider router
        import sys as _s; _s.path.insert(0, r"D:\Projects\study-pad"); import ai_providers as _ai
        out = {}
        ok = lambda xs: [x for x in xs or [] if len(x.get("choices", [])) == 4 and 0 <= x.get("a", -1) < 4]
        for n, d in per_chunk.items():
            NL = chr(10)
            one = (f"=== CHUNK {n}{NL}COMPETENCY CHECKS:{NL}" + NL.join(f"- {c}" for c in d["checks"]) + f"{NL}ONE-LINERS:{NL}"
                   + NL.join(f"- {o}" for o in d["ol"]) + f"{NL}CHUNK TEXT:{NL}" + d["text"][:7000])
            for tries in range(4):
                try:
                    _r = _ai.chat([{"role": "user", "content": prompt + one}], job="lesson-quiz", json_mode=True); txt = _r["content"]
                    data = json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]; c = (data.get("chunks") or [data])[0]
                    out[n] = (ok(c.get("checks")), ok(c.get("oneliners"))); print("chunk", n, "via", _r.get("slot"), len(out[n][0]), len(out[n][1]), flush=True); break
                except Exception as e:
                    print("chunk", n, "retry", str(e)[:120], flush=True); __import__("time").sleep(20)
            else: out[n] = ([], [])
        return out
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=900, headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": __import__("os").environ.get("KIT_MODEL") or MODEL, "max_tokens": 20000, "response_format": {"type": "json_object"},
                            "messages": [{"role": "user", "content": prompt + body}]})
    j = r.json()
    if "choices" not in j: print("OPENROUTER ERROR:", str(j.get("error"))[:400]); raise SystemExit(1)
    txt = j["choices"][0]["message"]["content"]
    print("tokens:", j.get("usage", {}).get("cost"))
    data = json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]
    ok = lambda xs: [x for x in xs or [] if len(x.get("choices", [])) == 4 and 0 <= x.get("a", -1) < 4]
    return {c["n"]: (ok(c.get("checks")), ok(c.get("oneliners"))) for c in data["chunks"]}


def where(doc, s, after=(1, 0.0)):
    """First (page, y) of text s at or after position `after` (page 1-based, y fraction)."""
    for i in range(after[0] - 1, len(doc)):
        h = doc[i].rect.height
        for r in doc[i].search_for(s):
            if i + 1 > after[0] or r.y0 / h > after[1]:
                return i + 1, round(r.y0 / h, 3)
    return None


def spots(doc, n, total):
    """Where chunk n's pins go: its start, its one-liners heading, its chunk quiz. Searches run from the chunk's start,
    so a chunk that begins below the previous chunk's one-liners on the same page doesn't grab those (2026-10-25 fix)."""
    start = where(doc, f"Chunk {n} of {total}") or (1, 0.05)
    cq_at = where(doc, f"Chunk {n} quiz", start)
    ol_at = where(doc, "Most high-yield one-liners", start)
    if ol_at and cq_at and ol_at > cq_at:          # no one-liners heading in this chunk: sit just above its quiz
        ol_at = None
    ol_at = ol_at or cq_at or start
    return start, ol_at, cq_at or ol_at


def relocate(folder, prefix, also=()):
    """Move this lecture's existing chunk pins to the right spots (no AI, keeps quiz files + scores + Anki links)."""
    lec = Path(folder)
    md = (lec / "build" / f"{prefix}.md").read_text(encoding="utf-8")
    pdf = next(lec.glob(f"{prefix} ai slides (one-shot, dark, with writing space).pdf"))
    doc = pymupdf.open(pdf)
    _, total = chunks(md)
    slug = re.sub(r"\W+", "_", prefix).strip("_")
    y = lambda v, d=0: round(min(max(v + d, 0.02), 0.9), 3)
    mine = lambda m: (str(m.get("file", "")).startswith((f"quiz_{slug}_c", f"{slug}_c"))
                      or (m.get("t") == "pin" and str(m.get("label", "")).startswith("Ch ")))
    for padpath in (pad_rel(pdf), *also):
        files = {pg: PAD / "data/marks" / (hashlib.md5(f"{padpath}|{pg}".encode()).hexdigest()[:16] + ".json") for pg in range(1, len(doc) + 1)}
        kit, keep = [], {}
        for pg, mf in files.items():
            old = json.loads(mf.read_text()) if mf.exists() else []
            kit += [m for m in old if mine(m)]; keep[pg] = [m for m in old if not mine(m)]
        moved = {}
        for m in kit:
            f = str(m.get("file", ""))
            c = re.search(r"_c(\d+)_", f) or re.match(r"Ch (\d+) of", str(m.get("label", "")))
            start, ol_at, cq_at = spots(doc, int(c.group(1)), total)
            if m.get("t") == "pin":
                pg, m["y"] = start[0], y(min(start[1], 0.76))   # near the page bottom: lift the stack so the 3 don't overlap
            elif f.endswith("_vocab.json"):
                pg, m["y"] = start[0], y(min(start[1], 0.76), 0.07)
            elif f.endswith("_checks.json"):
                pg, m["y"] = start[0], y(min(start[1], 0.76), 0.14)
            elif f.endswith(("_oneliners.json", "_olq.json")):
                pg, m["y"] = ol_at[0], y(ol_at[1])
            else:                                                 # _cq.json
                pg, m["y"] = cq_at[0], y(cq_at[1], 0.05)
            moved.setdefault(pg, []).append(m)
        for pg, mf in files.items():
            new = keep[pg] + moved.get(pg, [])
            if new or mf.exists():
                mf.write_text(json.dumps(new))    # ASCII (json.dumps default): pad_annotate reads cp1252
        print(padpath, "->", sum(map(len, moved.values())), "kit stickies placed")
        check_kit(padpath, slug, len(doc))


def main(folder, prefix, name):
    lec = Path(folder)
    md = (lec / "build" / f"{prefix}.md").read_text(encoding="utf-8")
    pdf = next(lec.glob(f"{prefix} ai slides (one-shot, dark, with writing space).pdf"))
    padpath = pad_rel(pdf)
    doc = pymupdf.open(pdf)
    rnd = random.Random(7)
    ch, total = chunks(md)
    key = answer_key(md)
    slug = re.sub(r"\W+", "_", prefix).strip("_")
    per = {}
    for n, text in ch.items():
        checks = [re.sub(r"\*", "", c).strip() for c in re.findall(r"🧠 \*\*Competency check:?\*\*:?\s*(.+)", text)]
        ol = [l.strip("- ").strip() for l in section(text, "one-liners").splitlines() if l.strip().startswith("-")]
        per[n] = {"text": text, "checks": checks, "ol": ol}
    ai = ai_mcqs(per)

    Q, NT = PAD / "data/quizzes", PAD / "data/notes"
    pins = {}
    def pin(pg, m):
        pins.setdefault(pg, []).append(m)
    for n in sorted(ch):
        start, ol_at, cq_at = spots(doc, n, total)
        y = lambda v, d=0: round(min(max(v + d, 0.02), 0.9), 3)
        files = []
        def save(kind, title, items):
            if items:
                fn = f"quiz_{slug}_c{n}_{kind}.json"
                (Q / fn).write_text(json.dumps({"title": title, "items": items}, ensure_ascii=False), encoding="utf-8")
                return fn
        v = save("vocab", f"🧸 {name} Ch{n} vocab", vocab_quiz(vocab(per[n]["text"]), rnd))
        c = save("checks", f"🧠 {name} Ch{n} competency checks", ai.get(n, ([], []))[0])
        o = save("olq", f"⚡ {name} Ch{n} one-liners quiz", ai.get(n, ([], []))[1])
        q = save("cq", f"📝 {name} Ch{n} chunk quiz", chunk_quiz(per[n]["text"], n, key))
        pin(start[0], {"t": "pin", "label": f"Ch {n} of {total}", "x": 0.72, "y": y(min(start[1], 0.76))})
        if v: pin(start[0], {"t": "quiz", "file": v, "label": f"🧸 Ch{n} vocab (1st)", "x": 0.72, "y": y(min(start[1], 0.76), 0.07), "w": 0.14})
        if c: pin(start[0], {"t": "quiz", "file": c, "label": f"🧠 Ch{n} competency checks (2nd)", "x": 0.72, "y": y(min(start[1], 0.76), 0.14), "w": 0.14})
        if per[n]["ol"]:
            nf = f"{slug}_c{n}_oneliners.json"
            lis = "".join("<li>" + re.sub(r"[*][*](.+?)[*][*]", r"<b>\1</b>", x) + "</li>" for x in per[n]["ol"])
            (NT / nf).write_text(json.dumps({"title": f"⚡ {name} Ch{n} one-liners", "html": "<p>⚡ <b>The must-knows for this chunk.</b></p><ul>" + lis + "</ul>"}, ensure_ascii=False), encoding="utf-8")
            pin(ol_at[0], {"t": "note", "file": nf, "label": f"⚡ Ch{n} one-liners", "x": 0.72, "y": y(ol_at[1]), "w": 0.14})
        if o: pin(ol_at[0], {"t": "quiz", "file": o, "label": f"⚡ Ch{n} one-liners quiz (3rd)", "x": 0.86, "y": y(ol_at[1]), "w": 0.12})
        if q: pin(cq_at[0], {"t": "quiz", "file": q, "label": f"📝 Ch{n} chunk quiz (4th)", "x": 0.72, "y": y(cq_at[1], 0.05), "w": 0.14})
        print(f"Ch{n}: vocab {bool(v)} checks {len(ai.get(n, ([], []))[0])} oneliners {len(per[n]['ol'])}/{len(ai.get(n, ([], []))[1])} quiz {len(chunk_quiz(per[n]['text'], n, key))}")
    for pg in range(1, len(doc) + 1):                     # replace this lecture's old pins, keep anything else on the page
        mf = PAD / "data/marks" / (hashlib.md5(f"{padpath}|{pg}".encode()).hexdigest()[:16] + ".json")
        old = json.loads(mf.read_text()) if mf.exists() else []
        keep = [m for m in old if not str(m.get("file", "")).startswith((f"quiz_{slug}_c", f"{slug}_c")) and not (m.get("t") == "pin" and str(m.get("label", "")).startswith("Ch "))]
        new = keep + pins.get(pg, [])
        if new or mf.exists():
            mf.write_text(json.dumps(new))                # ASCII (json.dumps default): pad_annotate reads cp1252
    print("pinned", sum(map(len, pins.values())), "on", padpath)
    check_kit(padpath, slug, len(doc))


RANK = (("Ch ", 0), ("_vocab.json", 1), ("_checks.json", 2), ("_oneliners.json", 3), ("_olq.json", 3), ("_cq.json", 4))


def check_kit(padpath, slug, npages, fix=True):
    """Free, instant pass after every kit placement (Alex 2026-10-25: "so it won't mess it up again").
    1) Order: walking the PDF top to bottom, chunks must go 1, 2, 3... and inside each chunk
       start pin -> vocab -> checks -> one-liners -> chunk quiz.  Reported loudly (a placement bug, fix the code).
    2) Overlap: two post-its on top of each other get nudged apart (fixed on the spot)."""
    seq, problems, nudged = [], [], 0
    for pg in range(1, npages + 1):
        mf = PAD / "data/marks" / (hashlib.md5(f"{padpath}|{pg}".encode()).hexdigest()[:16] + ".json")
        if not mf.exists():
            continue
        marks = json.loads(mf.read_text())
        stick = sorted((m for m in marks if m.get("t") in ("quiz", "note", "pin", "game")), key=lambda m: m.get("y", 0))
        for i, m in enumerate(stick):                      # same column and closer than one post-it height -> slide down
            for o in stick[:i]:
                if abs(m.get("x", 0) - o.get("x", 0)) < 0.1 and abs(m.get("y", 0) - o.get("y", 0)) < 0.065 and fix:
                    m["y"] = round(min(o.get("y", 0) + 0.07, 0.93), 3); nudged += 1
        if nudged and fix:
            mf.write_text(json.dumps(marks))
        for m in sorted(marks, key=lambda m: m.get("y", 0)):
            f, lab = str(m.get("file", "")), str(m.get("label", ""))
            mine = f.startswith((f"quiz_{slug}_c", f"{slug}_c")) or (m.get("t") == "pin" and lab.startswith("Ch "))
            if not mine:
                continue
            c = re.search(r"_c(\d+)_", f) or re.match(r"Ch (\d+) of", lab)
            rank = next(r for k, r in RANK if (lab.startswith(k) if k == "Ch " else f.endswith(k)))
            seq.append(((int(c.group(1)), rank), pg, lab))
    for a, b in zip(seq, seq[1:]):
        if b[0] < a[0]:
            problems.append(f"p{b[1]} '{b[2]}' comes after p{a[1]} '{a[2]}'")
    print(f"✅ kit check {padpath.rsplit('/', 1)[-1]}: order OK" if not problems else
          f"❌ kit check {padpath.rsplit('/', 1)[-1]}: {len(problems)} out of order:\n  " + "\n  ".join(problems))
    if nudged:
        print(f"   nudged {nudged} overlapping post-it(s) apart")
    return problems


if __name__ == "__main__":
    main(*sys.argv[1:4])
