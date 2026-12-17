"""Jarvis Avatar server (own code). Stages 2-3: /say -> Kokoro speech -> WebSocket -> the avatar page.

Run:  server\.venv\Scripts\python.exe -m uvicorn app:app --app-dir server --host 127.0.0.1 --port 8200
API (kept compatible with the old Jarvis so callers can switch by changing the port):
  POST /say   {"text": "<emote:Waving><expr:happy> Hi!", "voice"?: "af_heart", "speed"?: 1.0}
  POST /tts   {"text": "...", "voice"?: "..."}   -> audio/wav bytes (no avatar playback)
  POST /stop  -> cut her off and clear the queue
  POST /react {"mood": "fire|big_fire|struggle|recovered|break|done", "pick"?: "Cheering"}
              or by hand: {"emote": "Waving", "expression": "happy", "hold_ms": 4000}
  GET  /animations   every move name she knows
  POST /thinking  /thinking_off    thought bubble on / off (also: /say {"thinking": true} = say it, then keep thinking)
  GET/POST /device_mode {"mode": "auto|pc|away|both"}   follow-me: which device talks + listens
  POST /mouth {"ms": 1800, "beats": 6}   flap her mouth (audio played elsewhere, e.g. the pad's read-aloud)
  WS   /mic   the page's microphone (16 kHz int16) -> "Hey Jarvis" listener -> inbox  (see listen.py)
  POST /ptt  /voice_cancel     push-to-talk / stop listening      GET /voice_state
  POST /break_answer {"answer": "yes|no"}   GET /break_state   POST /annoy {} | {"stop": true}   (study breaks, breaks.py)
  GET/POST /settings  âš™ï¸ gear (voice, sounds, fx, lights, idle moves, Anki reactions, follow-up, captions); POST /settings/preview
  POST /send_message {"text": "..."}   the page's typing box -> Claude's inbox      GET /claude_status
  POST /squeak  (audio/wav body, from squeak-recorder.html) -> her click sound = Alex's own squeaky toy
  POST /play_sfx {"audio_path": "/sfx/kenney/pepSound1.ogg", "volume"?: 0.3}
  POST /react {"fx": "pose:heart_hands:6"}  hand-built poses; {"fx": "confetti"}, {"light": "party"}
  GET  /health
  WS   /ws    page connection (server -> page messages: speak, stop)
"""
from __future__ import annotations

import asyncio
import io
import json
import re
import threading
import time
import uuid
from pathlib import Path

import soundfile as sf
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import moves
import device_mode
import listen
import breaks
import piper

HERE = Path(__file__).resolve().parent
AUDIO = HERE / "audio"; AUDIO.mkdir(exist_ok=True)
# the Jarvis Pad's read-aloud times its highlight from "the newest output_*.wav" in this folder (old Riko layout);
# set JARVIS_LEGACY_AUDIO to it and every clip is also copied there under that name
import os as _os
LEGACY_AUDIO = Path(_os.environ["JARVIS_LEGACY_AUDIO"]) if _os.environ.get("JARVIS_LEGACY_AUDIO") else None


def _legacy_copy(name: str, audio, sr):
    if LEGACY_AUDIO:
        try:
            sf.write(LEGACY_AUDIO / f"output_{name}", audio, sr, subtype="PCM_16")
        except OSError:
            pass
MODEL_DIR = Path("D:/Local voice/kokoro")
DEFAULT_VOICE = "af_heart"

# ---------------------------------------------------------------- settings (the page's âš™ï¸ gear)
SETTINGS_FILE = HERE / "settings.json"
DEFAULTS = {"voice": DEFAULT_VOICE, "reaction_sounds": "mix", "reaction_fx": "on", "reaction_lights": "on",
            "idle_moves": "on", "anki_reactions": "on", "followup_s": 0, "captions": "on"}


def settings() -> dict:
    try:
        return {**DEFAULTS, **json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(DEFAULTS)

app = FastAPI(title="Jarvis Avatar server")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/audio", StaticFiles(directory=AUDIO), name="audio")

# ---------------------------------------------------------------- speech (Kokoro, local)
_kokoro = None
_tts_lock = threading.Lock()   # one ONNX session; one synthesis at a time


def _engine():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(MODEL_DIR / "kokoro-v1.0.onnx"), str(MODEL_DIR / "voices-v1.0.bin"))
    return _kokoro


def synth(text: str, voice: str | None = None, speed: float = 1.0):
    """Returns (float32 samples, sample rate). voice: a Kokoro id (af_heart) or "piper:Cori"; None = the gear's pick."""
    voice = voice or settings()["voice"]
    if voice.startswith("piper:"):
        return piper.synth(text, voice)
    lang = "en-gb" if voice.startswith("b") else "en-us"
    with _tts_lock:
        return _engine().create(text, voice=voice, speed=max(0.5, min(2.0, speed)), lang=lang)


# ---------------------------------------------------------------- text helpers
TAG = re.compile(r"<(emote|expr|expression|fx|light):([^>]*)>", re.I)


def resolve(tags: dict) -> dict:
    """Turn tag words into things the page can play: emote -> animation url, expr -> a face the model has."""
    out = dict(tags)
    if tags.get("emote"):
        out["emote_url"] = moves.find_animation(tags["emote"])
    if "expr" in tags:
        out["expr"] = moves.find_expression(tags["expr"])
    return out


def parse_tags(text: str):
    """Pull <emote:X> <expr:Y> ... out of the text. Returns (clean text, {kind: value})."""
    tags = {}
    for kind, val in TAG.findall(text):
        tags[{"expression": "expr"}.get(kind.lower(), kind.lower())] = val.strip()
    clean = TAG.sub("", text)
    clean = re.sub(r"[*_`#]+", "", clean)            # markdown that would be read out loud
    clean = re.sub(r"https?://\S+", "a link", clean)
    return re.sub(r"\s+", " ", clean).strip(), tags


def sentences(text: str, min_len: int = 40):
    """Split into speakable chunks. The FIRST chunk is kept short so she starts talking fast."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?â€¦])\s+", text) if p.strip()]
    out, buf = [], ""
    for p in parts:
        buf = f"{buf} {p}".strip()
        if len(buf) >= (20 if not out else min_len):
            out.append(buf); buf = ""
    if buf:
        out.append(buf)
    return out


# ---------------------------------------------------------------- page connections
clients: set[WebSocket] = set()


async def broadcast(msg: dict):
    dead = []
    for ws in list(clients):
        try:
            await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept(); clients.add(ws)
    await ws.send_json({"type": "voice_ui", "state": mic["listener"].state if mic["listener"] else "off"})
    await ws.send_json(device_mode.state())
    await ws.send_json({"type": "settings", **settings()})
    try:
        while True:
            await ws.receive_text()     # page -> server messages (later stages)
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(ws)


# ---------------------------------------------------------------- speaking queue
queue: asyncio.Queue = asyncio.Queue()
generation = 0   # bumped by /stop so queued work is dropped
speaking_until = 0.0   # rough end time of what's been sent to the page
last_said = {"text": "", "t": 0.0}
FOLLOWUP_S = 0.0   # (live value: settings()["followup_s"])   # >0: after she answers he can keep talking w/o "Hey Jarvis" for this long (old Jarvis: off)


class SayIn(BaseModel):
    text: str
    voice: str | None = None
    speed: float | None = None
    emote: str | None = None
    expression: str | None = None
    thinking: bool = False
    ack: bool = False        # quick "on it" line: jumps ahead of anything queued


SOUND_STYLE = "mix"   # mix | cute | meme | off
SFX_VOLUME = 0.3


async def speaker():
    loop = asyncio.get_running_loop()
    while True:
        gen, utt_id, chunks, voice, speed, _tags = await queue.get()
        global speaking_until
        for i, (chunk, ctags) in enumerate(chunks):
            if gen != generation:
                break
            t0 = time.perf_counter()
            audio, sr = await loop.run_in_executor(None, synth, chunk, voice, speed)
            if gen != generation:
                break
            name = f"{utt_id}_{i}.wav"
            sf.write(AUDIO / name, audio, sr, subtype="PCM_16"); _legacy_copy(name, audio, sr)
            dur = len(audio) / sr
            speaking_until = max(time.time(), speaking_until) + dur
            last_said.update(text=(last_said["text"] + " " + chunk)[-600:] if time.time() - last_said["t"] < 30 else chunk, t=time.time())
            await broadcast({
                "type": "speak", "id": utt_id, "seq": i, "last": i == len(chunks) - 1,
                "url": f"/audio/{name}", "text": chunk, "duration": round(len(audio) / sr, 3),
                "tags": ctags, "synth_ms": round((time.perf_counter() - t0) * 1000),
            })


async def _speak_now(utt_id, chunks, voice, speed, tags):
    global speaking_until
    loop = asyncio.get_running_loop()
    for i, (chunk, ctags) in enumerate(chunks):
        audio, sr = await loop.run_in_executor(None, synth, chunk, voice, speed)
        name = f"{utt_id}_{i}.wav"; sf.write(AUDIO / name, audio, sr, subtype="PCM_16"); _legacy_copy(name, audio, sr)
        dur = len(audio) / sr; speaking_until = max(time.time(), speaking_until) + dur
        await broadcast({"type": "speak", "id": utt_id, "seq": i, "last": i == len(chunks) - 1, "ack": True,
                         "url": f"/audio/{name}", "text": chunk, "duration": round(dur, 3), "tags": ctags})


async def follow_me():
    device_mode.start()
    while True:
        try:
            st = device_mode.tick()
            if st:
                await broadcast(st)
        except Exception as e:
            print("[device_mode]", e)
        await asyncio.sleep(1)


last_activity = {"t": time.time()}
IDLE_MOVES = ["Fan Face Idle", "Check Nails Idle", "Happy Idle", "Look Around", "Stretch", "Thoughtful Head Nod"]
IDLE_AFTER_S, LOW_POWER_AFTER_S = 120, 300


async def idle_life():
    """Fidget moves every 30-60 s after 2 min with no Anki/pad activity; low power after 5 min with no PC input."""
    import random
    nxt, low = time.time() + 60, False
    while True:
        await asyncio.sleep(2)
        now = time.time()
        try:
            idle_pc = now - device_mode.pc_last_input()
            want_low = idle_pc > LOW_POWER_AFTER_S and device_mode.state()["pc"] and now > speaking_until
            if want_low != low:
                low = want_low; await broadcast({"type": "low_power", "on": low})
        except Exception:
            pass
        busy = now < speaking_until or (mic["listener"] and mic["listener"].state != "standby")
        if now > nxt and not busy and now - last_activity["t"] > IDLE_AFTER_S and not low and settings()["idle_moves"] != "off":
            nxt = now + 30 + random.random() * 30
            url = moves.find_animation(random.choice(IDLE_MOVES))
            if url:
                await broadcast({"type": "react", "emote_url": url, "idle": True})


async def cleanup():
    while True:   # delete clips older than 1 hour
        cutoff = time.time() - 3600
        for f in list(AUDIO.glob("*.wav")) + (list(LEGACY_AUDIO.glob("output_*.wav")) if LEGACY_AUDIO else []):
            try:
                if f.stat().st_mtime < cutoff:
                    f.unlink(missing_ok=True)
            except OSError:
                pass
        await asyncio.sleep(600)


@app.on_event("startup")
async def _start():
    asyncio.create_task(speaker()); asyncio.create_task(cleanup()); asyncio.create_task(follow_me()); asyncio.create_task(idle_life())
    breaks.init(broadcast, lambda text: say(SayIn(text=text, ack=True)))
    threading.Thread(target=listen.load_models, daemon=True).start()   # ~20 s, in the background
    await asyncio.get_running_loop().run_in_executor(None, _engine)   # load the voice model up front


@app.post("/say")
async def say(body: SayIn):
    # per-sentence moves + faces: split the RAW text (tags kept) so each spoken chunk carries the tags written before it
    raw_chunks = sentences(re.sub(r"\s+", " ", body.text).strip())
    chunks, pending = [], {}
    for rc in raw_chunks:
        t, tg = parse_tags(rc)
        pending.update(tg)
        if t:
            chunks.append((t, resolve(pending))); pending = {}
    first = dict(chunks[0][1]) if chunks else {}
    if body.emote: first["emote"] = body.emote
    if body.expression: first["expr"] = body.expression
    if chunks and (body.emote or body.expression):
        chunks[0] = (chunks[0][0], resolve(first))
    tags = chunks[0][1] if chunks else resolve(pending)
    utt_id = uuid.uuid4().hex[:10]
    await broadcast({"type": "thinking", "on": bool(body.thinking)})   # a real answer ends the thinking bubble
    if chunks and body.ack:          # speak right away, beside the queue (the page plays acks first); returns once the clip is made
        await _speak_now(utt_id, chunks, body.voice or None, body.speed or 1.0, tags)
    elif chunks:
        await queue.put((generation, utt_id, chunks, body.voice or None, body.speed or 1.0, tags))
    else:
        await broadcast({"type": "react", "emote_url": tags.get("emote_url"), "expr": tags.get("expr"), "hold_ms": 4000})   # tags only, no speech
    return {"ok": True, "id": utt_id, "chunks": len(chunks), "tags": tags, "pages": len(clients)}


@app.post("/stop")
async def stop():
    global generation, speaking_until
    generation += 1; speaking_until = time.time()
    while not queue.empty():
        queue.get_nowait()
    await broadcast({"type": "stop"})
    return {"ok": True}


@app.post("/tts")
async def tts(body: SayIn):
    text, _ = parse_tags(body.text)
    audio, sr = await asyncio.get_running_loop().run_in_executor(None, synth, text, body.voice or None, body.speed or 1.0)
    buf = io.BytesIO(); sf.write(buf, audio, sr, format="WAV", subtype="PCM_16")
    return Response(buf.getvalue(), media_type="audio/wav")


@app.get("/health")
async def health():
    return {"ok": True, "pages": len(clients), "queued": queue.qsize(), "voice_loaded": _kokoro is not None}


class ReactIn(BaseModel):
    mood: str | None = None
    pick: str | None = None
    emote: str | None = None
    expression: str | None = None
    hold_ms: int | None = None
    fx: str | None = None
    light: str | None = None
    force: bool = False      # react even while she's talking


@app.post("/react")
async def react(body: ReactIn):
    """Silent reaction: a move + a face (+ effects/light/sound names for stage 4). Moods come from moves.MOODS."""
    if body.mood:
        if body.mood not in moves.MOODS:
            return JSONResponse({"ok": False, "error": f"mood must be one of {sorted(moves.MOODS)}"}, 400)
        if time.time() < speaking_until and not body.force:
            return {"ok": True, "skipped": "she's talking"}
        if settings()["anki_reactions"] == "off" and not body.force:
            return {"ok": True, "skipped": "reactions off"}
        r = moves.pick_mood(body.mood, body.pick)
        msg = {"type": "react", "mood": body.mood, "emote_url": r["move"], "expr": r["face"], "hold_ms": r["hold"],
               "fx": r["fx"], "light": r["light"][0], "light_ms": r["light"][1],
               "sounds": moves.pick_sound(r["sound"], r["move"], settings()["reaction_sounds"]), "volume": SFX_VOLUME}
    else:
        msg = {"type": "react", "emote_url": moves.find_animation(body.emote) if body.emote else None,
               "expr": moves.find_expression(body.expression), "hold_ms": body.hold_ms or 4000,
               "fx": body.fx, "light": body.light, "light_ms": body.hold_ms or 4000}
    if body.mood and settings()["reaction_fx"] == "off": msg["fx"] = None
    if body.mood and settings()["reaction_lights"] == "off": msg["light"] = None
    await broadcast(msg)
    if body.mood in ("break_nudge", "long_break"):
        asyncio.create_task(breaks.nudge(body.mood))
    return {"ok": True, **{k: v for k, v in msg.items() if k != "type"}, "pages": len(clients)}


@app.get("/animations")
async def animations():
    return {"count": len(c := moves.catalog()), "moves": sorted(c.values())}


@app.post("/thinking")
async def thinking_on():
    await broadcast({"type": "thinking", "on": True}); return {"ok": True}


@app.post("/thinking_off")
async def thinking_off():
    await broadcast({"type": "thinking", "on": False}); return {"ok": True}


class SfxIn(BaseModel):
    audio_path: str
    volume: float = SFX_VOLUME
    delay_ms: int = 0
    max_ms: int = 0


@app.post("/play_sfx")
async def play_sfx(body: SfxIn):
    url = body.audio_path if body.audio_path.startswith("/") else "/" + body.audio_path
    await broadcast({"type": "sfx", "url": url, "volume": body.volume, "delay_ms": body.delay_ms, "max_ms": body.max_ms})
    return {"ok": True}


@app.get("/device_mode")
async def get_device_mode():
    return device_mode.state()


@app.post("/device_mode")
async def post_device_mode(body: dict):
    try:
        st = device_mode.set_mode(str(body.get("mode", "")))
    except ValueError as e:
        return JSONResponse({"ok": False, "error": str(e)}, 400)
    await broadcast(st); return st


class MouthIn(BaseModel):
    ms: int = 0
    beats: int | None = None
    stop: bool = False
    file: str | None = None      # Anki add-on: a card's sound file (say_karyorrhexis.mp3) -> flap per syllable; iPad plays it
    url: str | None = None       # an add-on sound (answer ding): away pages just play it, no flap


@app.post("/mouth")
async def mouth(body: MouthIn):
    if body.file:
        name = Path(body.file).name
        if not re.fullmatch(r"[\w\- .]+\.(mp3|wav|ogg|m4a)", name):
            return {"ok": False, "error": "not an audio file"}
        if body.url:
            await broadcast({"type": "mouth", "ms": 0, "file": name, "flap": False}); return {"ok": True, "sfx": True}
        if time.time() < speaking_until:
            return {"ok": True, "skipped": "she's talking"}
        try:
            import soundfile as _sf
            ms = int(_sf.info(str(_anki_media_dir() / name)).duration * 1000)
        except Exception:
            ms = 1500
        try:
            guide = json.loads(PRONUNCIATIONS.read_text(encoding="utf-8")).get(name[4:-4], [""])[0]
            beats = max(1, len([x for x in guide.split("-") if x]))
        except Exception:
            beats = max(2, round(ms / 280))
        await broadcast({"type": "mouth", "ms": max(300, ms - 150), "beats": beats, "file": name})
        return {"ok": True, "ms": ms, "beats": beats}
    await broadcast({"type": "mouth", "ms": 0 if body.stop else body.ms, "beats": body.beats})
    return {"ok": True}


# ---------------------------------------------------------------- "Hey Jarvis" listener
class _SrvView:
    """What the listener needs to know about the speaker side."""
    @property
    def followup_until(self):
        return speaking_until + float(settings()["followup_s"]) if last_said["t"] and float(settings()["followup_s"]) > 0 else 0

    def speaking(self):
        return time.time() < speaking_until

    def last_said(self):
        return last_said["text"]

    def barge(self):
        asyncio.get_event_loop().create_task(stop())


mic = {"ws": None, "listener": None}


async def _handle_events(events):
    for ev in events:
        if ev.get("state") == "thinking" and "audio" in ev:
            audio = ev.pop("audio")
            await broadcast(ev)
            text = await asyncio.get_running_loop().run_in_executor(None, listen.transcribe, audio)
            for done in mic["listener"].finish(text):
                await broadcast(done)
        else:
            await broadcast(ev)


async def _live_transcript(lst, audio):
    """Words appear in the voice pill while he's still talking (the old talk loop did this too)."""
    try:
        text = await asyncio.get_running_loop().run_in_executor(None, lambda: listen.transcribe(audio, partial=True))
        if text and lst.state in ("listening", "countdown") and mic["listener"] is lst:
            lst.transcript_live = text   # partial=True: the page only updates the words (the countdown bar keeps draining)
            await broadcast({"type": "voice_ui", "state": lst.state, "transcript": text, "partial": True})
    finally:
        lst.partial_busy = False


@app.websocket("/mic")
async def mic_ws(ws: WebSocket):
    await ws.accept()
    if mic["ws"]:                          # newest page wins; the old one is told to STEP BACK (not retry) until it's clicked/looked at again
        try:
            await mic["ws"].send_json({"yield": True}); await mic["ws"].close()
        except Exception: pass
    mic["ws"], mic["listener"] = ws, listen.Listener(_SrvView())
    lst = mic["listener"]
    await broadcast({"type": "voice_ui", "state": "standby"})
    try:
        while True:
            msg = await ws.receive()
            if msg.get("bytes"):
                if lst.state in ("standby", "wake", "followup", "listening", "countdown"):
                    await _handle_events(lst.feed(msg["bytes"]))
                    part = lst.partial_audio()
                    if part is not None:
                        asyncio.create_task(_live_transcript(lst, part))
            elif msg.get("text"):
                d = json.loads(msg["text"])
                if d.get("ptt"): lst.push_to_talk()
                if d.get("cancel"): await _handle_events(lst.cancel())
            elif msg.get("type") == "websocket.disconnect":
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        if mic["ws"] is ws:
            mic["ws"] = mic["listener"] = None
            await broadcast({"type": "voice_ui", "state": "off"})


@app.post("/ptt")
async def ptt():
    if not mic["listener"]:
        return {"ok": False, "error": "no mic connected"}
    mic["listener"].push_to_talk(); return {"ok": True}


@app.post("/voice_cancel")
async def voice_cancel():
    if mic["listener"]:
        await _handle_events(mic["listener"].cancel())
    return {"ok": True}


@app.get("/voice_state")
async def voice_state():
    lst = mic["listener"]
    st = lst.state if lst else "off"
    return {"busy": st in ("wake", "followup", "listening", "countdown", "thinking") or time.time() < speaking_until, "speaking": time.time() < speaking_until,
            "state": st, "transcript": lst.transcript if lst else "", "models_ready": bool(listen._models["stt"])}


@app.post("/activity")
async def activity(body: dict | None = None):
    """Anki add-on / pad: he's studying right now (no idle fidgets)."""
    last_activity["t"] = time.time()
    return await breaks.on_activity()


@app.post("/voice_ui")
async def voice_ui(body: dict):
    """The pad cuts her off for its own read-aloud: {"state": "barge"} / "standby" / "release"."""
    st = str(body.get("state", ""))
    if st == "barge":
        await stop()
    await broadcast({"type": "voice_ui", "state": st, "hold": body.get("hold")}); return {"ok": True}


_media = []


def _anki_media_dir() -> Path:
    if not _media:
        try:
            import urllib.request
            req = urllib.request.Request("http://127.0.0.1:8765", json.dumps({"action": "getMediaDirPath", "version": 6}).encode())
            _media.append(Path(json.loads(urllib.request.urlopen(req, timeout=3).read())["result"]))
        except Exception:
            _media.append(Path.home() / "AppData/Roaming/Anki2/User 1/collection.media")
    return _media[0]


PRONUNCIATIONS = Path.home() / "Desktop/Claude Office/Study/pronunciations.json"


@app.get("/anki_media/{name}")
async def anki_media(name: str):
    if not re.fullmatch(r"[\w\- .]+\.(mp3|wav|ogg|m4a)", name):
        return JSONResponse({"error": "bad name"}, 400)
    f = _anki_media_dir() / name
    return Response(f.read_bytes(), media_type="audio/mpeg") if f.is_file() else JSONResponse({"error": "missing"}, 404)


@app.post("/break_answer")
async def break_answer(body: dict):
    return await breaks.answer(str(body.get("answer", "")))


@app.get("/break_state")
async def break_state():
    return breaks.state()


@app.post("/annoy")
async def annoy(body: dict | None = None):
    if body and body.get("stop"):
        await breaks.stop_annoy(); return {"ok": True, "state": "none"}
    breaks.start_annoy(); return {"ok": True, "state": "annoying"}


@app.get("/settings")
async def get_settings():
    kokoro = sorted(_engine().get_voices()) if _kokoro else []
    return {"current": settings(), "voices": kokoro + piper.list_voices()}


@app.post("/settings")
async def post_settings(body: dict):
    cur = settings()
    for k, v in body.items():
        if k in DEFAULTS:
            cur[k] = v
    SETTINGS_FILE.write_text(json.dumps(cur, indent=1), encoding="utf-8")
    await broadcast({"type": "settings", **cur})
    return cur


@app.post("/settings/preview")
async def preview(body: dict):
    """Say a sample line in a voice (without saving it)."""
    v = str(body.get("voice") or settings()["voice"])
    await say(SayIn(text="Hi! This is how I sound with this voice.", voice=v))
    return {"ok": True}


DROP = Path("D:/Projects/study-pad/data/drop")   # same folder the pad's ðŸ“Ž uses, so Claude finds attachments in one place


@app.post("/send_message")
async def send_message(body: dict):
    """The page's chat bar (ported from the pad's Jarvis chat): text + optional picture (data URL) or file {name, b64}.
    Lands in Claude's inbox like "Hey Jarvis"; attachments are saved to the pad's drop folder and named in the line."""
    import base64
    text = str(body.get("text", "")).strip()
    line = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "typed-avatar"}
    stamp = time.strftime("%Y%m%d_%H%M%S")
    try:
        DROP.mkdir(parents=True, exist_ok=True)
        img = str(body.get("img") or "")
        if img.startswith("data:image/"):
            ext = "png" if "png" in img[:30] else "jpg"
            raw = base64.b64decode(img.split(",", 1)[1])
            if len(raw) > 25_000_000:
                return JSONResponse({"ok": False, "error": "picture over 25 MB"}, 400)
            p = DROP / f"avatar_pic_{stamp}.{ext}"; p.write_bytes(raw); line["image"] = str(p)
            text = text or "[Alex pasted a picture: look at it]"
        f = body.get("file") or {}
        if f.get("b64"):
            raw = base64.b64decode(f["b64"])
            if len(raw) > 25_000_000:
                return JSONResponse({"ok": False, "error": "file over 25 MB"}, 400)
            name = re.sub(r"[^\w.\- ]+", "_", str(f.get("name") or "file"))[:80]
            p = DROP / f"{stamp}_{name}"; p.write_bytes(raw); line["file"] = str(p)
            text = (text or "[Alex attached a file: look at it]") + f"  [ðŸ“Ž FILE he attached: {p}]"
    except (ValueError, OSError) as e:
        return JSONResponse({"ok": False, "error": f"attachment failed ({e})"}, 400)
    if not text:
        return JSONResponse({"ok": False, "error": "empty"}, 400)
    line["text"] = text
    with listen.INBOX.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    return {"ok": True, "claude": _claude_alive()}


def _claude_alive() -> bool:
    hb = listen.HEARTBEAT
    return hb.exists() and time.time() - hb.stat().st_mtime < 20


@app.get("/claude_status")
async def claude_status():
    return {"connected": _claude_alive()}


SQUEAK = HERE.parent / "client" / "public" / "sounds" / "squeak.wav"


@app.post("/squeak")
async def upload_squeak(request: Request):
    """Alex's recorded squeaky-toy sound (trimmed in squeak-recorder.html). Keeps the previous one as squeak_prev.wav."""
    data = await request.body()
    if len(data) > 2_000_000 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return JSONResponse({"ok": False, "error": "send a short WAV file"}, 400)
    try:
        info = sf.info(io.BytesIO(data))
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"not a readable WAV ({e})"}, 400)
    if info.duration > 3.05:
        return JSONResponse({"ok": False, "error": "longer than 3 seconds"}, 400)
    SQUEAK.parent.mkdir(parents=True, exist_ok=True)
    if SQUEAK.exists():
        SQUEAK.replace(SQUEAK.with_name("squeak_prev.wav"))
    SQUEAK.write_bytes(data)
    await broadcast({"type": "squeak_updated", "t": time.time()})
    try:   # also hand it to Claude in the chat (Alex 12/17: "send it to this Claude conversation")
        with listen.INBOX.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "via": "upload",
                                "text": f"Alex recorded a new click squeak ({info.duration:.2f}s) in the squeak recorder",
                                "file": str(SQUEAK)}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return {"ok": True, "seconds": round(info.duration, 2)}
