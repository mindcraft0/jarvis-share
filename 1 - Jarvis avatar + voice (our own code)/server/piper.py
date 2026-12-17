"""Piper voices (Cori etc.) through piper.exe (ported from our Riko-build add-on). One persistent
`piper.exe --json-input` per voice, so after the first line each sentence takes ~0.1 s.
Voice ids look like "piper:cori". PIPER_HOME = the folder with src/piper/piper.exe and voices/<name>/*.onnx."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path

import soundfile as sf

PIPER_HOME = Path(os.getenv("PIPER_HOME", str(Path.home() / "Desktop" / "grape ai chat test" / "piper_tts_server")))
PIPER_EXE = PIPER_HOME / "src" / "piper" / "piper.exe"
VOICES = PIPER_HOME / "voices"
_procs: dict[str, subprocess.Popen] = {}
_lock = threading.Lock()


def list_voices() -> list[str]:
    if not PIPER_EXE.exists() or not VOICES.is_dir():
        return []
    return sorted(f"piper:{d.name}" for d in VOICES.iterdir() if d.is_dir() and any(d.glob("*.onnx")))


def _proc(name: str) -> subprocess.Popen:
    p = _procs.get(name)
    if p is not None and p.poll() is None:
        return p
    model = sorted((VOICES / name).glob("*.onnx"))[0]
    cmd = [str(PIPER_EXE), "--model", str(model), "--json-input"]
    if model.with_suffix(".onnx.json").exists():
        cmd += ["--config", str(model.with_suffix(".onnx.json"))]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         cwd=str(PIPER_EXE.parent), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    _procs[name] = p
    return p


def synth(text: str, voice: str):
    """Returns (float32 samples, sample rate), like the Kokoro path."""
    name = voice.split(":", 1)[1]
    out = Path(tempfile.gettempdir()) / f"piper_{os.getpid()}_{threading.get_ident()}.wav"
    with _lock:
        p = _proc(name)
        p.stdin.write((json.dumps({"text": text, "output_file": str(out)}) + "\n").encode("utf-8")); p.stdin.flush()
        p.stdout.readline()                      # piper prints the path when the file is done
    audio, sr = sf.read(str(out), dtype="float32")
    out.unlink(missing_ok=True)
    return audio, sr
