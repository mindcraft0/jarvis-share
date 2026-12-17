"""Fake a person talking to the mic: Kokoro says 'Hey Jarvis' + a question, streamed in real time to /mic.
Prints every voice_ui event and the new inbox line.  Usage: python tests/listen_test.py [--ptt]"""
import asyncio, json, sys, time
from pathlib import Path
import numpy as np, websockets
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as A   # reuses the server's Kokoro wrapper

def say(text, voice="am_michael"):
    a, sr = A.synth(text, voice)
    idx = np.arange(0, len(a), sr / 16000).astype(int)          # 24 kHz -> 16 kHz
    return (np.clip(a[idx], -1, 1) * 32767).astype(np.int16)

async def main(ptt):
    sil = lambda s: np.zeros(int(16000 * s), dtype=np.int16)
    parts = [sil(1.0)] + ([] if ptt else [say("Hey Jarvis!"), sil(0.4)]) + [say("What does the left ventricle do?"), sil(2.0)]
    audio = np.concatenate(parts)
    inbox = A.listen.INBOX; before = inbox.read_text(encoding="utf-8").count("\n") if inbox.exists() else 0
    events = []
    async with websockets.connect("ws://127.0.0.1:8200/ws") as ui, websockets.connect("ws://127.0.0.1:8200/mic") as mic:
        async def watch():
            async for m in ui:
                d = json.loads(m)
                if d.get("type") == "voice_ui": events.append(d); print("  ui:", d)
        w = asyncio.create_task(watch()); await asyncio.sleep(0.3)
        if ptt: await mic.send(json.dumps({"ptt": True}))
        for i in range(0, len(audio), 1280):
            await mic.send(audio[i:i + 1280].tobytes()); await asyncio.sleep(0.08)
        t = time.time()
        while time.time() - t < 15 and not any(e["state"] in ("claude", "offline", "standby") and e is not events[0] for e in events[1:]):
            await asyncio.sleep(0.3)
        w.cancel()
    lines = inbox.read_text(encoding="utf-8").splitlines()[before:] if inbox.exists() else []
    print("NEW INBOX LINES:", lines)

asyncio.run(main("--ptt" in sys.argv))
