"""🎙️ Record the room mic to a WAV (to test clap_lights.py on real claps). Alex 11/30.
  python record_claps.py 60 claps_1130.wav      -> 60 s from the default mic (same mic + settings as clap_lights.py)
"""
import sys, wave
import numpy as np
import soundcard as sc

secs = float(sys.argv[1]) if len(sys.argv) > 1 else 60
out = sys.argv[2] if len(sys.argv) > 2 else "claps_test.wav"
RATE = 44100
mic = sc.default_microphone()
print("recording", secs, "s from", mic.name, flush=True)
with mic.recorder(samplerate=RATE, channels=1, blocksize=441) as rec:
    x = rec.record(numframes=int(RATE * secs))[:, 0]
x = np.clip(x, -1, 1)
w = wave.open(out, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
w.writeframes((x * 32767).astype("int16").tobytes()); w.close()
print("saved", out, "peak", round(float(np.abs(x).max()), 3), flush=True)
