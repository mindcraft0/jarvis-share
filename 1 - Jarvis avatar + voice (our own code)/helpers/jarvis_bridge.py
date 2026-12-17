"""Jarvis bridge: lets Alex's laptop (at school, over Tailscale) reach Claude's inbox on the home PC.

Stdlib only. Run:  python jarvis_bridge.py [bind_address] [port]
  bind_address: this PC's Tailscale IP (100.x.y.z) so it's reachable ONLY over the tailnet.
                Default 127.0.0.1 (local testing).
  port:         default 8110

Every request needs the header  X-Jarvis-Token: <contents of jarvis_bridge_token.txt>
and must come from localhost or a Tailscale address (100.64.0.0/10).

GET  /status              {"claude_listening": bool, "heartbeat_age": s}
POST /inbox               body = an inbox event (text, source, anki_card...). Appended to
                          claude_inbox.jsonl with "via": "remote", so Claude answers as text.
POST /ptt                 push-to-talk press from the laptop remote's Select (touches claude_ptt).
POST /react               {mood} from laptop Anki: forwarded to Alexa's /react (silent cheer/pout).
GET  /replies?after=N     Claude's text replies for the laptop: {"items": [...], "next": M}.
                          Claude writes them to claude_replies.jsonl (one JSON object per line:
                          {"ts", "text", "audio"?, "card_id"?}) via jarvis_reply.py.
GET  /audio/<name>        a reply's WAV from replies_audio/ (Claude's voice, played in his headphones).
"""
import ipaddress
import json
import re
import secrets
import sys
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
INBOX = ROOT / "claude_inbox.jsonl"
REPLIES = ROOT / "claude_replies.jsonl"
AUDIO_DIR = ROOT / "replies_audio"
HEARTBEAT = ROOT / "claude_heartbeat"
TOKEN_FILE = ROOT / "jarvis_bridge_token.txt"
TAILNET = ipaddress.ip_network("100.64.0.0/10")
MAX_BODY = 64_000

if not TOKEN_FILE.exists():
    TOKEN_FILE.write_text(secrets.token_urlsafe(24), encoding="utf-8")
TOKEN = TOKEN_FILE.read_text(encoding="utf-8").strip()


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


class Handler(BaseHTTPRequestHandler):
    def _allowed(self) -> bool:
        ip = ipaddress.ip_address(self.client_address[0])
        if not (ip.is_loopback or ip in TAILNET):
            return False
        return secrets.compare_digest(self.headers.get("X-Jarvis-Token", ""), TOKEN)

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._allowed():
            return self._json(403, {"error": "forbidden"})
        url = urlparse(self.path)
        if url.path == "/status":
            age = time.time() - HEARTBEAT.stat().st_mtime if HEARTBEAT.exists() else None
            return self._json(200, {"claude_listening": age is not None and age < 20, "heartbeat_age": age})
        if url.path == "/replies":
            after = int(parse_qs(url.query).get("after", ["0"])[0])
            lines = _lines(REPLIES)
            if after > len(lines):          # replies file was reset
                after = 0
            items = [json.loads(l) for l in lines[after:] if l.strip()]
            return self._json(200, {"items": items, "next": len(lines)})
        if url.path == "/kit/ask_jarvis/__init__.py":   # laptop pulls the latest add-on code
            data = (ROOT / "anki_addon_ask_jarvis" / "__init__.py").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/x-python; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if url.path.startswith("/audio/"):
            name = url.path[len("/audio/"):]
            f = AUDIO_DIR / name
            if not re.fullmatch(r"reply_[\w]+\.wav", name) or not f.is_file():
                return self._json(404, {"error": "no such audio"})
            data = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        return self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self._allowed():
            return self._json(403, {"error": "forbidden"})
        if urlparse(self.path).path == "/ptt":   # laptop remote's Select = push-to-talk (same as home)
            (ROOT / "claude_ptt").touch()
            return self._json(200, {"ok": True})
        if urlparse(self.path).path in ("/react", "/mouth", "/activity", "/break_answer"):   # laptop Anki -> Alexa
            try:
                n = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(min(n, 300)) or b"{}")
                route = urlparse(self.path).path
                fwd = ({"mood": str(body.get("mood", ""))[:20]} if route == "/react" else
                       {"file": str(body.get("file", ""))[:80]} if route == "/mouth" else
                       {"answer": str(body.get("answer", ""))[:5]} if route == "/break_answer" else {})
                req = urllib.request.Request("http://127.0.0.1:8100" + route, data=json.dumps(fwd).encode(),
                                             headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=5) as r:
                    return self._json(200, json.loads(r.read()))
            except Exception as e:
                return self._json(502, {"error": str(e)})
        if urlparse(self.path).path != "/inbox":
            return self._json(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length", "0"))
        if n <= 0 or n > MAX_BODY:
            return self._json(400, {"error": "bad length"})
        try:
            event = json.loads(self.rfile.read(n))
            assert isinstance(event, dict) and str(event.get("text", "")).strip()
        except Exception:
            return self._json(400, {"error": "bad json"})
        event = {k: event[k] for k in ("text", "source", "anki_card") if k in event}
        event["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
        event["via"] = "remote"
        with open(INBOX, "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
        return self._json(200, {"ok": True})

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % args))


if __name__ == "__main__":
    bind = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8110
    print(f"Jarvis bridge on http://{bind}:{port}  (token in {TOKEN_FILE.name})", flush=True)
    ThreadingHTTPServer((bind, port), Handler).serve_forever()
