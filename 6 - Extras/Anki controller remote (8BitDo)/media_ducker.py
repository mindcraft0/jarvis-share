"""Pause other audio while Alex talks to Alexa/Jarvis, resume it after.

Polls Alexa's server  GET /voice_state  -> {"busy": bool}. When a conversation starts, it pauses
every Windows media session that is PLAYING (YouTube in Chrome, Spotify, lecture videos...), using
the same media controls as the keyboard's play/pause key. When the conversation ends, it resumes
only the sessions it paused.

Run:   python media_ducker.py [server_url]
       home PC: default http://127.0.0.1:8100
       laptop:  python media_ducker.py http://YOUR-PC-TAILSCALE-IP:8100
Needs: pip install winrt-runtime winrt-Windows.Media.Control winrt-Windows.Foundation winrt-Windows.Foundation.Collections
"""
import asyncio
import json
import sys
import time
import urllib.request

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as SessionManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
)

SERVER = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8100").rstrip("/")
POLL_S = 0.3
RESUME_AFTER_IDLE_S = 1.5   # wait a moment after the conversation ends, so back-and-forth doesn't flap


LOG_FILE = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "media_ducker.log")


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def busy() -> bool | None:
    try:
        with urllib.request.urlopen(SERVER + "/voice_state", timeout=2) as r:
            return bool(json.load(r).get("busy"))
    except Exception:
        return None   # server unreachable: change nothing


IGNORE_APPS = ("mpv",)   # Anki plays card audio (Say It words) through mpv: short clips, leave them alone


async def playing_sessions(mgr):
    out = []
    for s in mgr.get_sessions():
        try:
            if any(a in s.source_app_user_model_id.lower() for a in IGNORE_APPS):
                continue
            info = s.get_playback_info()
            if info and info.playback_status == Status.PLAYING:
                # Alexa's own page can grab Chrome's media slot (her looping "thinking" sound). Never pause her;
                # YouTube Music is handled by the Keep Playing extension directly (2026-10-18).
                props = await s.try_get_media_properties_async()
                if props and (props.title or "").strip().lower() in ("alexa", "jarvis"):
                    continue
                out.append(s)
        except Exception:
            pass
    return out


async def main():
    mgr = await SessionManager.request_async()
    paused = []          # sessions we paused (only these get resumed)
    in_convo = False     # sweep ONCE when a conversation starts (before she speaks), so her own
    idle_since = None    # voice in Chrome is never mistaken for "other audio" and paused
    log(f"media ducker watching {SERVER}/voice_state")
    while True:
        b = busy()
        if b and not in_convo:
            in_convo, idle_since = True, None
            for s in await playing_sessions(mgr):
                try:
                    if await s.try_pause_async():
                        paused.append(s)
                        log(f"paused {s.source_app_user_model_id}")
                except Exception as e:
                    log(f"pause failed: {e}")
        elif b:
            idle_since = None
        elif b is False and in_convo:
            idle_since = idle_since or time.monotonic()
            if time.monotonic() - idle_since >= RESUME_AFTER_IDLE_S:
                for s in paused:
                    try:
                        ok = await s.try_play_async()
                        log(f"resume {s.source_app_user_model_id}: accepted={ok}")
                    except Exception as e:
                        log(f"resume failed: {e}")
                # Some players (YouTube in Chrome) accept "play" and then stay paused. Check twice and
                # press play again if needed, unless a new conversation already started.
                for wait_s in (1.5, 2.5):
                    await asyncio.sleep(wait_s)
                    if busy():
                        break
                    for s in paused:
                        try:
                            if s.get_playback_info().playback_status != Status.PLAYING:
                                ok = await s.try_play_async()
                                log(f"re-resume {s.source_app_user_model_id} (was still paused): accepted={ok}")
                        except Exception as e:
                            log(f"re-resume failed: {e}")
                paused, in_convo, idle_since = [], False, None
        await asyncio.sleep(POLL_S)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
