"""📱💻 Follow-me: Jarvis talks + listens on ONE device, the one used last (ported from our 10/26 add-on).
Modes (saved in device_mode.json next to this file):
    auto - PC keyboard/mouse -> PC on, iPad off; touching the Jarvis Pad (via Tailscale) -> iPad on, PC off
    pc   - PC only      away - iPad (any non-local page) only      both - every device on
PC activity = Windows' last-input time. iPad activity = the pad server's data/away_last_active.
PC input within 3 s of iPad activity still counts as the iPad (the pad's Anki/music buttons press keys on the PC).
"""
from __future__ import annotations

import ctypes
import json
import time
from pathlib import Path

STATE_FILE = Path(__file__).resolve().parent / "device_mode.json"
AWAY_FILE = Path("D:/Projects/study-pad/data/away_last_active")
MODES = ("auto", "pc", "away", "both")
ALIASES = {"ipad": "away", "computer": "pc", "desktop": "pc", "follow": "auto", "all": "both"}
IPAD_ECHO_S = 3.0

_s = {"mode": "auto", "active": "pc", "pc_t": 0.0, "away_t": 0.0, "sent": None, "hits": []}
try:
    _s["mode"] = json.loads(STATE_FILE.read_text())["mode"]
except (OSError, ValueError, KeyError):
    pass


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def pc_last_input() -> float:
    lii = _LII(ctypes.sizeof(_LII), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    idle_ms = (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF
    return time.time() - idle_ms / 1000


def away_last() -> float:
    try:
        return float(AWAY_FILE.read_text())
    except (OSError, ValueError):
        return 0.0


def state() -> dict:
    m, a = _s["mode"], _s["active"]
    return {"type": "device_mode", "mode": m, "active": a,
            "pc": m in ("pc", "both") or (m == "auto" and a == "pc"),
            "away": m in ("away", "both") or (m == "auto" and a == "away")}


def start() -> None:
    _s["pc_t"], _s["away_t"] = pc_last_input(), away_last()
    _s["active"] = "away" if _s["away_t"] > _s["pc_t"] else "pc"


def tick() -> dict | None:
    """Call about once a second. Returns the new state if it changed (to broadcast), else None."""
    away_t, pc_t = away_last(), pc_last_input()
    if away_t > _s["away_t"]:
        _s["away_t"] = away_t; _s["active"] = "away"
    if pc_t > _s["pc_t"] + 0.5:
        _s["pc_t"] = pc_t
        if pc_t - _s["away_t"] > IPAD_ECHO_S:
            # something on the PC fakes one input a minute, so real use = input on 2+ ticks within 6 s
            _s["hits"] = [t for t in _s["hits"] if pc_t - t < 6] + [pc_t]
            if len(_s["hits"]) >= 2:
                _s["active"] = "pc"
    st = state(); key = (st["mode"], st["pc"], st["away"])
    if key != _s["sent"]:
        _s["sent"] = key; return st
    return None


def set_mode(mode: str) -> dict:
    m = ALIASES.get(mode.lower(), mode.lower())
    if m not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    _s["mode"] = m; _s["sent"] = None
    STATE_FILE.write_text(json.dumps({"mode": m}))
    return state()
