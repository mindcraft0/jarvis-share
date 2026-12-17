"""Claude's written answer for the Jarvis Pad 💬 panel (shown on the iPad, read aloud there when Alex is away from home).
  python pad_reply.py "text"     (or pipe text on stdin)
  python pad_reply.py --html "<p>rich <b>answer</b></p>"   (or --html-file answer.html)
    Rich replies (Alex 11/3: "like ChatGPT"): any HTML (lists, tables, <img src="/media/x.png">), plus tap-to-open links:
      <a data-note="note_file.json">open the note</a>      <a data-quiz="quiz_file.json">take the quiz</a>
      <a data-goto="CVP (cardio)/.../x.pdf" data-page="12">go to p12</a>   (data-page alone = page in the current PDF)"""
import json
import sys
import urllib.request
from pathlib import Path

args = sys.argv[1:]
html = False
if "--html-file" in args:
    i = args.index("--html-file"); text = Path(args[i + 1]).read_text(encoding="utf-8"); html = True
elif "--html" in args:
    args.remove("--html"); html = True; text = " ".join(args) if args else sys.stdin.read()
else:
    text = " ".join(args) if args else sys.stdin.read()
body = {"text": text.strip()}
if html:
    body["html"] = True
r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8130/api/reply", json.dumps(body).encode(),
                           headers={"Content-Type": "application/json"}), timeout=5).read()
print("reply posted", json.loads(r)["id"])
