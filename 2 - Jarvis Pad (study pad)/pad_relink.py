"""Keep stickies (marks) and ink attached to a PDF when it is renamed or moved.  Claude, 2026-10-24

Marks/ink files are named md5("<path>|<page>"), so a renamed PDF used to lose them. This keeps a small ID card per PDF
in data/pdf_index.json (path -> size, pages that have marks/ink). When an indexed path disappears and exactly one NEW
PDF with the same byte size shows up, its marks/ink files are moved to the new path's names. Nothing else changes:
pad_annotate.py / pad_note.py / pad_quiz.py still just use the path. Logged to data/relink.log.

  python pad_relink.py          # one pass (pad_server.py also runs this every 2 minutes)
"""
import hashlib
import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
DATA = HERE / "data"
INDEX = DATA / "pdf_index.json"
LOG = DATA / "relink.log"
MAX_PAGE = 400


def key(path, page):
    return hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16]


def existing_keys():
    return {f.stem for kind in ("marks", "ink") for f in (DATA / kind).glob("*.json")}


def pages_with_files(path, have=None):
    have = existing_keys() if have is None else have
    return [n for n in range(1, MAX_PAGE + 1) if key(path, n) in have]


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def move(kind, old, new):
    src, dst = DATA / kind / f"{old}.json", DATA / kind / f"{new}.json"
    if not src.exists():
        return
    if dst.exists() and kind == "marks":              # merge: keep everything already on the new page too
        a, b = json.loads(dst.read_text(encoding="utf-8")), json.loads(src.read_text(encoding="utf-8"))
        have = {json.dumps(m, sort_keys=True) for m in a}
        dst.write_text(json.dumps(a + [m for m in b if json.dumps(m, sort_keys=True) not in have]))
        src.unlink()
    elif not dst.exists():
        src.rename(dst)


def run():
    try:
        idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
    except Exception:  # noqa: BLE001
        idx = {}
    now = {}
    for p in ROOT.rglob("*.pdf"):
        rel = p.relative_to(ROOT).as_posix()
        if "/." not in "/" + rel:
            now[rel] = p.stat().st_size
    missing = [r for r in idx if r not in now and idx[r].get("pages")]
    new = [r for r in now if r not in idx]
    moved = 0
    for old in missing:
        cands = [r for r in new if now[r] == idx[old]["size"]]
        if len(cands) != 1:
            continue                                     # none, or ambiguous: leave it alone
        nr = cands[0]
        for n in idx[old]["pages"]:
            for kind in ("marks", "ink"):
                move(kind, key(old, n), key(nr, n))
        log(f"relinked {len(idx[old]['pages'])} page(s): {old}  ->  {nr}")
        new.remove(nr)
        idx.pop(old)
        moved += 1
    have = existing_keys()
    for r, size in now.items():                          # refresh every ID card (cheap: one directory listing)
        idx[r] = {"size": size, "pages": pages_with_files(r, have)}
    for r in [r for r in idx if r not in now and not idx[r].get("pages")]:
        idx.pop(r)                                       # forget PDFs that vanished with nothing pinned
    INDEX.write_text(json.dumps(idx))
    return moved


def refresh_pages(path):
    """Call after pinning something so the ID card knows this page has stickies."""
    try:
        idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
        p = ROOT / path
        idx[path] = {"size": p.stat().st_size, "pages": pages_with_files(path)}
        INDEX.write_text(json.dumps(idx))
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    print("relinked:", run())
