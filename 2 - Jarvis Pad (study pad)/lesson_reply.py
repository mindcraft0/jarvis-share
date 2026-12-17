"""🎓 Claude's answer to a lesson-mode check (pad_server.py /api/lesson_grade with grader=claude waits for this file).
  python lesson_reply.py <id> ok|miss "<what Jarvis says out loud>"
"""
import json, sys
from pathlib import Path

rid, verdict, say = sys.argv[1], sys.argv[2].lower(), " ".join(sys.argv[3:])
f = Path(__file__).parent / "data" / "lesson_replies" / f"{rid}.json"
f.parent.mkdir(parents=True, exist_ok=True)
f.write_text(json.dumps({"ok": verdict == "ok", "say": say}, ensure_ascii=False), encoding="utf-8")
print("sent", rid, verdict)
