"""✏️ Draw It sticky (Alex 11/7): a task + blank notebook paper; he draws, Submit → a cheap vision AI grades it against the key.
Right = 🎉 + gold seal. Wrong = 1-3 notes, the paper resets (his last try stays as a faint 👻 he can toggle) so he can try again.

  python pad_drawit.py --title "Compliance graph" --q "Draw pressure (↑) vs volume (→) for an artery and a vein. Label which is more compliant." \
      --key "axes: pressure vertical, volume horizontal" --key "artery = steep line" --key "vein = flatter line, labeled more compliant" \
      --path "<pdf>" --page 42 --x 0.6 --y 0.3 [--hint "flat = floppy"]
(default place: the page Alex is on now, from data/latest.json)
"""
import argparse, hashlib, json, re, sys, time
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True); ap.add_argument("--q", required=True)
    ap.add_argument("--key", action="append", required=True, help="one MUST point (repeat)")
    ap.add_argument("--hint", default="")
    ap.add_argument("--path"); ap.add_argument("--page", type=int)
    ap.add_argument("--x", type=float, default=0.84); ap.add_argument("--y", type=float); ap.add_argument("--w", type=float, default=0.14)
    a = ap.parse_args()
    st = json.loads((DATA / "latest.json").read_text())
    path, page = a.path or st["path"], a.page or st["page"]
    did = "dr_" + re.sub(r"[^a-z0-9]+", "_", a.title.lower()).strip("_")[:40] + "_" + time.strftime("%m%d%H%M%S")
    (DATA / "drawits").mkdir(exist_ok=True)
    (DATA / "drawits" / f"{did}.json").write_text(json.dumps({"title": a.title, "q": a.q, "key": a.key, "hint": a.hint, "path": path, "page": page,
                                                              "made": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False), encoding="utf-8")
    mf = DATA / "marks" / (hashlib.md5(f"{path}|{page}".encode()).hexdigest()[:16] + ".json")
    marks = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    y = a.y if a.y is not None else 0.05 + 0.13 * len([m for m in marks if m.get("t") in ("quiz", "note")])
    marks.append({"t": "note", "kind": "drawit", "drawit": did, "file": "drawit:" + did, "label": a.title, "x": a.x, "y": round(y, 4), "w": a.w})
    mf.write_text(json.dumps(marks))
    print(f"✏️ Draw It pinned on p{page}: {did}")

if __name__ == "__main__":
    main()
