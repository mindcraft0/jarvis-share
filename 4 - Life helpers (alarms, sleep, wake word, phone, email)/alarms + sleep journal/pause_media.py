"""Pause every app that's playing media (YouTube/YT Music in Chrome, Spotify, players) via Windows media controls. Alex 11/5 (night mode).
Run with Python 3.13 (winrt packages). Prints what it paused."""
import asyncio
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M

PLAYING = 4

async def main():
    mgr = await M.request_async()
    paused = []
    for s in mgr.get_sessions():
        try:
            if s.get_playback_info().playback_status == PLAYING:
                await s.try_pause_async(); paused.append(s.source_app_user_model_id)
        except Exception:
            pass
    print("paused:", ", ".join(paused) or "nothing was playing")

asyncio.run(main())
