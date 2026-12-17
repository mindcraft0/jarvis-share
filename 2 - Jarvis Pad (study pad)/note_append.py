"""📌 Add Jarvis's answer to a 📝 note (Alex 2026-10-28: "if I ask questions in notes, add the answer to the note").
Appends a Q&A block at the bottom of data/notes/<note>.json; the note panel shows it next time it opens.  Claude
  python note_append.py <note file> "<his question>" answer.html     (or the HTML itself as the 3rd argument)
"""
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
note, question, body = sys.argv[1], sys.argv[2], sys.argv[3]
html = Path(body).read_text(encoding="utf-8") if Path(body).is_file() else body
f = DATA / "notes" / Path(note).name
n = json.loads(f.read_text(encoding="utf-8"))
block = (f"<div style='margin-top:14px;padding:10px 12px;border-left:4px solid #ffd166;background:#ffd16614;border-radius:8px'>"
         f"<b>❓ {question}</b><div style='margin-top:6px'>{html}</div></div>")
n["html"] = n.get("html", "") + block
f.write_text(json.dumps(n, ensure_ascii=False), encoding="utf-8")
print("added to", f.name)
