"""Live wake-word test: say "hey jarvis" (or alexa / hey mycroft) into your mic.
Runs locally on the CPU; no audio leaves the PC.

    "D:/Local voice/wakeword/.venv/Scripts/python.exe" "D:/Local voice/wakeword/listen.py" [hey_jarvis|alexa|hey_mycroft|hey_rhasspy]
Ctrl+C to stop.
"""
import sys, time, winsound
import numpy as np, sounddevice as sd
from openwakeword.model import Model

word = sys.argv[1] if len(sys.argv) > 1 else 'alexa'
THRESH = 0.5
m = Model(wakeword_models=[word], inference_framework='onnx')
print(f'Listening for "{word.replace("_", " ")}" ... (Ctrl+C to stop)')
last = 0
with sd.InputStream(samplerate=16000, channels=1, dtype='int16', blocksize=1280) as mic:
    while True:
        frame, _ = mic.read(1280)
        score = list(m.predict(frame[:, 0]).values())[0]
        if score > THRESH and time.time() - last > 2:
            last = time.time()
            print(f'{time.strftime("%H:%M:%S")}  WAKE WORD heard (score {score:.2f})')
            winsound.Beep(880, 150)
