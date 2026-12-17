"""☕ Study-break helper (ported from our Riko-build add-on, 10/17). The Anki add-on posts mood break_nudge
(tired) or long_break (100+ min today) -> she yawns, then asks; remote X/A = yes, B = no (or click the card).
States (saved in break_state.json so the remote helper knows A/B mean yes/no): asking (30 s) -> on_break
(countdown) -> none. Not back 5 min after the break ends -> annoy mode (annoy.py: music + Discord + nudges).
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BREAK_FILE = Path(os.environ.get("JARVIS_BREAK_FILE", HERE / "break_state.json"))   # the remote helper reads this
ANNOY_STOP = HERE / "annoy_stop"
LINES = [
    "You've been going hard. Want a five minute break? Stretch, water, then we'll crush the rest.",
    "Your brain's getting tired, I can tell. Quick five minute break?",
    "Little break time? Five minutes away from the screen and you'll come back sharper.",
]
LONG_LINE = "You've studied a lot today. Want a real fifteen minute break? Food, a walk, anything."

_b = {"state": "none", "minutes": 5, "until": 0.0, "task": None}
_hooks = {"broadcast": None, "say": None}


def init(broadcast, say):
    """broadcast(msg) and say(text) are async functions from app.py."""
    _hooks.update(broadcast=broadcast, say=say); _save()


def _save():
    BREAK_FILE.write_text(json.dumps({k: _b[k] for k in ("state", "minutes", "until")}), encoding="utf-8")


def state() -> dict:
    return {k: _b[k] for k in ("state", "minutes", "until")}


async def _say(text):
    asyncio.create_task(_hooks["say"](text))


async def nudge(mood: str):
    """After a break_nudge / long_break reaction: wait for the yawn, then ask."""
    if _b["state"] != "none":
        return
    mins = 15 if mood == "long_break" else 5
    line = random.choice(LINES) if mood == "break_nudge" else LONG_LINE
    await asyncio.sleep(7.5)
    await prompt(mins, line + " Press X for yes, or B for no.")


async def prompt(minutes: int, line: str):
    _b.update(state="asking", minutes=minutes, until=time.time() + 30); _save()
    await _hooks["broadcast"]({"type": "break_prompt", "minutes": minutes, "seconds": 30})
    await _say(line)

    async def timeout():
        await asyncio.sleep(31)
        if _b["state"] == "asking":
            await finish(silent=True)
    _b["task"] = asyncio.create_task(timeout())


async def finish(silent: bool = False, line: str = ""):
    if _b.get("task") and _b["task"] is not asyncio.current_task():
        _b["task"].cancel()
    _b.update(state="none", until=0.0, task=None); _save()
    await _hooks["broadcast"]({"type": "break_end"})
    if not silent and line:
        await _say(line)


async def answer(ans: str) -> dict:
    ans = ans.lower()
    if _b["state"] == "asking":
        if _b.get("task"):
            _b["task"].cancel()
        if ans != "yes":
            await finish(line="Okay, let's keep going!"); return {"ok": True, "state": "none"}
        mins = _b["minutes"]
        _b.update(state="on_break", until=time.time() + mins * 60); _save()
        await _hooks["broadcast"]({"type": "break_timer", "seconds": mins * 60})
        await _say(f"Enjoy your break! I'll call you back in {mins} minutes.")

        async def call_back():
            await asyncio.sleep(mins * 60)
            if _b["state"] != "on_break":
                return
            await _hooks["broadcast"]({"type": "break_over"})
            await _hooks["broadcast"]({"type": "react", "expr": "happy", "hold_ms": 4000})
            await _say("Break's over! Ready for a few more cards?")
            await asyncio.sleep(5 * 60)
            if _b["state"] == "on_break":          # still not back 5 min later: annoy mode
                start_annoy()
        _b["task"] = asyncio.create_task(call_back())
        return {"ok": True, "state": "on_break", "minutes": mins}
    if _b["state"] == "annoying":                  # A/B during annoy mode = "I'm back"
        ANNOY_STOP.touch(); await finish(line="There you are! Welcome back."); return {"ok": True, "state": "none"}
    if _b["state"] == "on_break":                  # A/B during the break = "I'm back"
        await finish(line="Welcome back! Let's go."); return {"ok": True, "state": "none"}
    return {"ok": True, "state": "none", "note": "nothing to answer"}


async def on_activity() -> dict:
    """He answered a card: a break / annoy mode ends."""
    if _b["state"] == "annoying":
        ANNOY_STOP.touch(); await finish(line="There you are! Welcome back."); return {"ok": True, "ended_annoy": True}
    if _b["state"] == "on_break":
        await finish(line="Welcome back! Let's go."); return {"ok": True, "ended_break": True}
    return {"ok": True}


def start_annoy():
    _b.update(state="annoying"); _save()
    subprocess.Popen([sys.executable, str(HERE / "annoy.py")], cwd=str(HERE), creationflags=0x08000000)


async def stop_annoy():
    ANNOY_STOP.touch(); await finish(silent=True)
