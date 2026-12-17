"""Open a PDF (and page) on Alex's study pad: python pad_goto.py "<path under hdm/ or a search word>" [page] [--game "<file under Games/>" [--label L] [--full]] [--anki "<deck>" (opens the 🃏 Anki panel)]"""
import json, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
opt = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
game, label, anki = opt("--game"), opt("--label"), opt("--anki")
args = [a for i, a in enumerate(sys.argv) if not a.startswith("--") and not (i and sys.argv[i - 1].startswith("--"))]
want, page = args[1], int(args[2]) if len(args) > 2 else 1
pdfs = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*.pdf")]
hit = want if want in pdfs else next((p for p in sorted(pdfs, key=len) if want.lower() in p.lower()), None)
if not hit:
    sys.exit(f"no PDF matches {want!r}")
(HERE / "data" / "goto.json").write_text(json.dumps({"id": time.time(), "path": hit, "page": page, **({"game": game, "label": label or "", "full": "--full" in sys.argv} if game else {}), **({"anki": anki} if anki else {})}))
print("pad will open:", hit, "p", page)
