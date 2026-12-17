"""🎙️ Local Whisper for phone calls (Groq key is dead). Run with the Riko venv python (has faster-whisper + CUDA):
  "<riko>\.venv\Scripts\python.exe" D:\Projects\phone\asr_server.py      POST raw WAV bytes to http://127.0.0.1:8140/asr -> {"text": ...}
Model stays loaded on the GPU (fast). Audio never leaves the PC."""
import io, json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
RIKO = r"D:\Projects\jarvis-avatar\helpers"
os.chdir(RIKO); sys.path.insert(0, RIKO)
os.environ.setdefault("LOCAL_WHISPER_MODEL", "large-v3-turbo")
from server.asr.transcribe import _get_local
model = _get_local()
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        segs, _ = model.transcribe(io.BytesIO(data), language="en", beam_size=1, vad_filter=True, condition_on_previous_text=False)
        segs = [{"text": s.text.strip(), "no_speech": round(s.no_speech_prob, 3), "logprob": round(s.avg_logprob, 3)} for s in segs]
        good = [s["text"] for s in segs if s["no_speech"] < 0.6 and s["logprob"] > -1.0]   # music / noise hallucinations score low
        out = json.dumps({"text": " ".join(good).strip(), "segments": segs}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
print("asr ready on 8140", flush=True)
ThreadingHTTPServer(("127.0.0.1", 8140), H).serve_forever()
