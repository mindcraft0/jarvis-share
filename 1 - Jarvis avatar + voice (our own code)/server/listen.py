"""Stage 5c: the "Hey Jarvis" listener (own code).

The avatar page streams its microphone here (16 kHz mono int16 over the /mic WebSocket, with the browser's echo
cancellation on). Only ONE page streams at a time: the device follow-me says is "on".

    standby â”€â”€"Hey Jarvis" (or push-to-talk, or speech right after she answered)â”€â”€â–¶ listening
    listening â”€â”€speech, then ~0.9 s of quietâ”€â”€â–¶ transcribing (Whisper) â”€â”€â–¶ a line in the inbox â”€â”€â–¶ standby

Whisper model: SPEECH_MODEL below. "large-v3" on the graphics card (same as the old Jarvis, best accuracy).
  ðŸ’¡ If Jarvis ever feels too heavy for the PC (slow, laggy, fans loud), switch to the lighter model:
     SPEECH_MODEL = "small.en" (runs on the CPU, a bit less accurate) or "large-v3-turbo" (GPU, ~half the memory).
     Set it with the env var JARVIS_SPEECH_MODEL, no code change needed.
Wake word: openWakeWord "hey_jarvis" model (free for personal, non-commercial use: CC BY-NC-SA 4.0).
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import threading
import time
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SPEECH_MODEL = os.environ.get("JARVIS_SPEECH_MODEL", "large-v3")
WAKE_THRESHOLD = 0.5
INBOX = Path(os.environ.get("JARVIS_INBOX", HERE / "inbox.jsonl"))         # stage 6: point at the real Claude inbox
HEARTBEAT = Path(os.environ.get("JARVIS_HEARTBEAT", HERE / "claude_heartbeat"))   # Claude's listener touches this
SR = 16000

_models = {"stt": None, "wake": None, "error": None, "live": None, "cpu": False}
_load_lock = threading.Lock()


def _cuda_dlls():
    sp = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    for d in glob.glob(str(sp / "*" / "bin")):
        try:
            os.add_dll_directory(d)
        except OSError:
            pass
        os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]


def load_models():
    """Load Whisper + the wake word (slow: ~20 s). Safe to call more than once."""
    with _load_lock:
        if _models["stt"] and _models["wake"]:
            return
        from openwakeword.model import Model
        _models["wake"] = Model(wakeword_models=[str(HERE / "models" / "hey_jarvis_v0.1.onnx")], inference_framework="onnx",
                                melspec_model_path=str(HERE / "models" / "melspectrogram.onnx"),
                                embedding_model_path=str(HERE / "models" / "embedding_model.onnx"))
        _cuda_dlls()
        from faster_whisper import WhisperModel
        try:
            if SPEECH_MODEL == "small.en":
                raise RuntimeError("CPU model requested")
            import ctranslate2
            if ctranslate2.get_cuda_device_count() == 0:   # no NVIDIA GPU (Intel/AMD graphics): go straight to the CPU model
                raise RuntimeError("no CUDA GPU found")
            _models["stt"] = WhisperModel(SPEECH_MODEL, device="cuda", compute_type="float16")
        except Exception as e:      # no GPU / out of memory -> the light CPU model
            print(f"[listen] {SPEECH_MODEL} on GPU unavailable ({e}); using small.en on CPU")
            _models["stt"] = WhisperModel("small.en", device="cpu", compute_type="int8")
            _models["cpu"] = True
            try:   # CPU-only PC: a tiny model just for the live words in the voice pill (the final text still uses small.en)
                _models["live"] = WhisperModel("tiny.en", device="cpu", compute_type="int8")
            except Exception as e2:
                print("[listen] no tiny.en for live words:", e2)
        print(f"[listen] ready: wake word + {SPEECH_MODEL}")


HALLUCINATIONS = {"thank you", "thanks for watching", "thank you for watching", "you", "bye", ""}


def transcribe(audio: np.ndarray, partial: bool = False) -> str:
    """Final text: best settings. partial=True (live words while talking): greedy + no VAD = much faster."""
    model = (_models["live"] or _models["stt"]) if partial else _models["stt"]
    segs, _ = model.transcribe(audio, language="en", vad_filter=not partial, beam_size=1 if partial else 5,
                               condition_on_previous_text=False,
                               initial_prompt="Jarvis, Claude, Anki, osteopathic, OPP, TBL, CVP.")
    parts = [s.text for s in segs if s.no_speech_prob < 0.6]
    text = " ".join(p.strip() for p in parts).strip()
    return "" if re.sub(r"[^a-z ]", "", text.lower()).strip() in HALLUCINATIONS else text


def similar(a: str, b: str) -> float:
    n = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower())
    return SequenceMatcher(None, n(a), n(b)).ratio()


class Listener:
    """One mic stream. feed() gets raw int16 bytes; returns a list of UI events to broadcast.
    UI states (same as the old talk loop, so the voice pill looks the same): standby -> wake (blue bar: start talking)
    -> listening (+ live transcript) -> countdown (green bar drains while you pause) -> thinking -> claude/offline."""
    # seconds, matched to the old talk loop Alex used every day (wake_recorder: COUNTDOWN_AFTER_S 0.2, silence 1.5, max 45;
    # push-to-talk: 15 s to start, 6 s pauses allowed so thinking mid-sentence doesn't send early, max 120)
    START_S, PAUSE_S, END_S, MAX_S = 6.0, 0.2, 1.5, 45.0
    PTT_START_S, PTT_END_S, PTT_MAX_S = 15.0, 6.0, 120.0

    def __init__(self, server):
        self.srv = server                 # needs: .speaking(), .last_said(), .followup_until, .barge()
        self.state = "standby"; self.transcript = ""
        self.buf = np.zeros(0, dtype=np.int16)          # leftover samples for 1280-sample wake frames
        self.rec: list[np.ndarray] = []                  # what we're recording
        self.heard_speech = False; self.quiet_s = 0.0; self.listen_t = 0.0
        self.noise = 0.006; self.wake_hits = 0; self.ptt = False
        self.countdown_sent = False; self.partial_t = 0.0; self.partial_busy = False; self.transcript_live = ""
        self.lim = (self.START_S, self.END_S, self.MAX_S)

    # -------- helpers
    def _ui(self, state, **kw):
        self.state = state
        return [{"type": "voice_ui", "state": state, **kw}]

    def push_to_talk(self):
        self.ptt = True

    def cancel(self):
        self.rec = []; self.heard_speech = False
        return self._ui("standby")

    # -------- main loop: called with every chunk from the page
    def feed(self, raw: bytes) -> list[dict]:
        if not _models["wake"]:
            return []
        x = np.frombuffer(raw, dtype=np.int16)
        events = []
        rms = float(np.sqrt(np.mean((x.astype(np.float32) / 32768) ** 2))) if len(x) else 0.0
        dt = len(x) / SR

        if self.state == "standby":
            self.noise += (min(rms, 0.05) - self.noise) * 0.02           # learn the room's background level
            self.buf = np.concatenate([self.buf, x])
            woke = False
            while len(self.buf) >= 1280:
                frame, self.buf = self.buf[:1280], self.buf[1280:]
                score = _models["wake"].predict(frame).get("hey_jarvis_v0.1", 0)
                self.wake_hits = self.wake_hits + 1 if score >= WAKE_THRESHOLD else 0
                if self.wake_hits >= 2:
                    woke = True; self.wake_hits = 0
            follow = time.time() < self.srv.followup_until and not self.srv.speaking() and rms > max(0.015, self.noise * 4)
            was_ptt = self.ptt
            if woke or self.ptt or follow:
                if woke and self.srv.speaking():
                    self.srv.barge(); events += [{"type": "voice_ui", "state": "barge"}]   # "Hey Jarvis" cuts her off
                _models["wake"].reset()
                self.ptt = False; self.rec = [x] if follow else []; self.heard_speech = follow
                self.quiet_s = 0.0; self.listen_t = time.time()
                self.countdown_sent = False; self.partial_t = time.time(); self.partial_busy = False
                self.lim = (self.PTT_START_S, self.PTT_END_S, self.PTT_MAX_S) if (was_ptt and not woke) else (self.START_S, self.END_S, self.MAX_S)
                if follow:
                    events += self._ui("followup", ms=int(self.START_S * 1000))
                else:
                    events += self._ui("wake", who="claude", ms=int(self.lim[0] * 1000))
            return events

        if self.state in ("wake", "followup", "listening", "countdown"):
            self.rec.append(x)
            loud = rms > max(0.012, self.noise * 3)
            if loud:
                if not self.heard_speech or self.state == "countdown":   # started talking / talking again after a pause
                    events += self._ui("listening", transcript=self.transcript_live or None)
                self.heard_speech = True; self.quiet_s = 0.0; self.countdown_sent = False
            else:
                self.quiet_s += dt
                if self.heard_speech and not self.countdown_sent and self.quiet_s > self.PAUSE_S:   # paused: the send bar drains
                    self.countdown_sent = True
                    events += self._ui("countdown", ms=int((self.lim[1] - self.PAUSE_S) * 1000))
            took = time.time() - self.listen_t
            if self.ptt:                                                # 2nd push-to-talk press: send now (or cancel if nothing said yet)
                self.ptt = False
                if not self.heard_speech:
                    self.rec = []; return events + self._ui("standby")
                took = self.lim[2] + 1
            if (self.heard_speech and self.quiet_s > self.lim[1]) or took > self.lim[2]:
                audio = np.concatenate(self.rec).astype(np.float32) / 32768
                self.rec = []; self.transcript_live = ""
                return events + self._ui("thinking", audio=audio)                # app.py transcribes off the audio thread
            if not self.heard_speech and took > self.lim[0]:            # woke but nobody spoke
                return self._ui("standby")
        return events

    def partial_audio(self):
        """Audio so far, if it's time for a live-transcript update (every ~0.8 s while talking), else None."""
        if self.state not in ("listening", "countdown") or not self.heard_speech or self.partial_busy:
            return None
        if time.time() - self.partial_t < (0.5 if _models["cpu"] else 0.6) or sum(len(r) for r in self.rec) < SR * 0.4:
            return None
        self.partial_t = time.time(); self.partial_busy = True
        return np.concatenate(self.rec).astype(np.float32) / 32768

    def finish(self, text: str) -> list[dict]:
        """After transcription: drop echoes/empties, write the inbox line."""
        if not text:
            return self._ui("standby")
        if similar(text, self.srv.last_said()) > 0.6:                   # the mic heard HER (speakers)
            print("[listen] dropped echo:", text)
            return self._ui("standby")
        line = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "text": text, "via": "voice-new"}
        with INBOX.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        alive = HEARTBEAT.exists() and time.time() - HEARTBEAT.stat().st_mtime < 20
        self.transcript = text
        events = self._ui("claude" if alive else "offline", transcript=text)
        self.state = "standby"        # the pill shows "Sent to Claude", but the ears go straight back to waiting for "Hey Jarvis"
        _models["wake"].reset()       # (bug found by Sonia's Jarvis 12/17: it stayed in 'claude' and never listened again)
        return events
