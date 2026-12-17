"""Jarvis draws on Alex's study pad page (shows up on the iPad within ~2 s, purple, own layer).

Coordinates are fractions of the page: x 0..1 left->right, y 0..1 top->bottom (same as data/latest.png).
  python pad_annotate.py '[{"t":"circle","x":0.42,"y":0.55,"r":0.05},
                           {"t":"arrow","x1":0.2,"y1":0.8,"x2":0.4,"y2":0.58},
                           {"t":"text","x":0.05,"y":0.85,"s":"cisterna chyli = lymph tank"},
                           {"t":"box","x":0.1,"y":0.1,"w":0.2,"h":0.1}]'
  --img <file> --x --y --w [--cap "text"]: put a picture on the page (copied into data/media/)
  options: --add (keep existing marks, default replaces), --clear, --path <pdf rel path> --page <n>
           (default: the page Alex is looking at now, from data/latest.json), "c":"#e53935" per item for color.
"""
import hashlib
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


state = json.loads((DATA / "latest.json").read_text())
path, page = arg("--path", state["path"]), int(arg("--page", (state.get("star") or {}).get("page", state["page"])))   # star page = where he asked
f = DATA / "marks" / (hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16] + ".json")
marks = json.loads(f.read_text()) if f.exists() and "--add" in sys.argv else []
if "--clear" not in sys.argv:
    marks += json.loads(next((a for a in sys.argv[1:] if a.strip().startswith("[")), "[]"))
if "--img" in sys.argv:   # --img <file> --x .6 --y .1 --w .35 [--cap "caption"]: put a picture on the page
    import shutil
    src = Path(arg("--img"))
    dst = DATA / "media" / (hashlib.md5(src.read_bytes()).hexdigest()[:12] + src.suffix.lower())
    dst.parent.mkdir(exist_ok=True); shutil.copy(src, dst)
    marks.append({"t": "img", "src": "/media/" + dst.name, "x": float(arg("--x", 0.62)), "y": float(arg("--y", 0.05)),
                  "w": float(arg("--w", 0.35)), **({"cap": arg("--cap")} if arg("--cap") else {})})
f.write_text(json.dumps(marks))
print(f"{len(marks)} marks on {path} p{page}")
