"""Drop redundant Say It clips (Alex, 2026-10-18): if a card says "erythematosus" AND "systemic lupus
erythematosus", keep only the full term. Also drops exact duplicate clips. One batched save.
Usage: python dedupe_say_it.py "<anki query>" [--apply]"""
import re, sys
from anki_batch import ac, apply

DIV = re.compile(r'<div class="say">(?:(?!</div>).)*?\[sound:([^\]]+)\]</div>', re.S)

def term(div, fn):
    m = re.match(r"say_(?!p_)(.+)\.mp3$", fn)
    if m:
        return m.group(1).lower()
    b = re.search(r"<b>(.*?)</b>", div, re.S)
    t = re.sub(r"<[^>]+>", "", b.group(1) if b else "").lower()
    return t.split(":")[0].strip()        # "retroperitoneal: RET-roh..." -> "retroperitoneal"

def inside(a, b):
    return a != b and re.search(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])", b) is not None

def plan(fields):
    out = {}
    for name, f in fields.items():
        v = f["value"]
        divs = [(m.group(0), term(m.group(0), m.group(1)), m.group(1)) for m in DIV.finditer(v)]
        if len(divs) < 2:
            continue
        drop, seen = [], set()
        for d, t, fn in divs:
            if fn in seen or any(inside(t, t2) for _, t2, _ in divs):
                drop.append((d, t))
            seen.add(fn)
        if drop:
            nv = v
            for d, _ in drop:
                nv = nv.replace(d, "", 1)
            out[name] = (nv, [t for _, t in drop], [t for _, t, _ in divs])
    return out

if __name__ == "__main__":
    q, go = sys.argv[1], "--apply" in sys.argv
    notes = ac("notesInfo", notes=ac("findNotes", query=q))
    todo = []
    for n in notes:
        p = plan(n["fields"])
        if p:
            todo.append((n, {k: v[0] for k, v in p.items()}))
            if not go and len(todo) <= 40:
                for k, (_, dropped, allt) in p.items():
                    print(f"  drop {dropped}  keep-from {allt}")
    print(f"{len(todo)} notes to clean (of {len(notes)})")
    if go and todo:
        print(apply(todo), "saved in one batch, scheduling unchanged")
