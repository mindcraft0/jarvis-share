"""Pin a 📝 note post-it (blue) on Alex's study pad. Tapping it opens the note in the side panel.

  python pad_note.py "Title" note.html   (or the HTML itself as the 2nd argument)
      HTML can use <h4>, <b>, <ul>, <table>, <div class="hook">…</div> (highlighted tip box), and <img src="/media/…">.
  options: --path <pdf> --page <n> --x .84 --y .12 --w .14  (default: the page he's on, top-right under any quiz post-it)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
args = sys.argv[1:]


def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default


title, body = args[0], args[1]
html = Path(body).read_text(encoding="utf-8") if Path(body).is_file() else body
slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:50] or "note"
(DATA / "notes").mkdir(exist_ok=True)
(DATA / "notes" / (slug + ".json")).write_text(json.dumps({"title": title, "html": html}, ensure_ascii=False), encoding="utf-8")

state = json.loads((DATA / "latest.json").read_text())
path, page = opt("--path", state["path"]), int(opt("--page", (state.get("star") or {}).get("page", state["page"])))   # star page = where he asked
mf = DATA / "marks" / (hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16] + ".json")
marks = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []   # utf-8: cp1252 default garbled emoji labels (11/16)
marks = [m for m in marks if not (m.get("t") == "note" and m.get("file") == slug + ".json")]
taken = [m for m in marks if m.get("t") in ("quiz", "note")]
y = float(opt("--y", 0.02 + 0.10 * len(taken)))               # stack under other post-its
marks.append({"t": "note", "file": slug + ".json", "label": title, "x": float(opt("--x", 0.84)), "y": y, "w": float(opt("--w", 0.14))})
mf.write_text(json.dumps(marks))
print(f"note pinned: {slug} on p{page}".encode("ascii", "replace").decode())
