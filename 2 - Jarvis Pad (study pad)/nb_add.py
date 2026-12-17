"""📥 Add a Jarvis entry to a lecture's notebook (Alex 11/7: circled-? look-ups).
Entries wait in data/nb_inbox/<md5(pdf path)>.json; the pad adds them to the notebook (live if it's open, else on next open)
as their own chunk: ──── separator, [p.N] link, "❓ <title>", then the html. Never overwrites what Alex is typing.

  python nb_add.py --path "<pdf path as the pad knows it>" --page 45 --title "Delayed compliance" --html-file entry.html
  python nb_add.py --path "..." --page 45 --title "..." --html "<p>…</p>"
"""
import argparse, hashlib, json, sys, time
from pathlib import Path
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass

DATA = Path(__file__).parent / "data"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", required=True)
    ap.add_argument("--page", type=int, required=True)
    ap.add_argument("--title", required=True)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--html")
    g.add_argument("--html-file")
    ap.add_argument("--line", help="❓ one-liner mode (Alex 11/7): the notebook gets just this line + a '💡 open' link to the sticky")
    ap.add_argument("--note", help="the 💡 sticky's file on the page, e.g. delayed_compliance_graph_drawn.json (pad_note.py prints the slug)")
    a = ap.parse_args()
    if a.line is None and a.html is None and a.html_file is None: ap.error("give --line (+ --note) or --html / --html-file")
    html = a.html if a.html is not None else (Path(a.html_file).read_text(encoding="utf-8") if a.html_file else "")
    d = DATA / "nb_inbox"; d.mkdir(exist_ok=True)
    f = d / (hashlib.md5(a.path.encode()).hexdigest()[:16] + ".json")
    try: items = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
    except Exception: items = []
    item = {"page": a.page, "title": a.title, "html": html, "ts": time.strftime("%Y-%m-%d %H:%M:%S")}
    if a.line is not None:
        nf = (a.note if (a.note or "").endswith(".json") else (a.note or "") + ".json") if a.note else None
        full = ""
        if nf and (DATA / "notes" / nf).is_file():
            try: full = json.loads((DATA / "notes" / nf).read_text(encoding="utf-8")).get("html", "")
            except Exception: full = ""
        if full:   # 📓 Alex 11/11: the notebook gets the WHOLE over-the-top note (pics, diagrams, baby mode), with the one-liner as its headline
            item["html"] = f'<p class="nbgist"><b>🔑 {a.line}</b></p>' + full
        else:
            item["line"] = a.line
            if nf: item["note"] = nf
    items.append(item)
    f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print(f"📥 queued for the notebook ({len(items)} waiting): {a.title} (p.{a.page})")

if __name__ == "__main__":
    main()
