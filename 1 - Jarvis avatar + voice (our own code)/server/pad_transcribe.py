"""Transcribe one audio file (a Jarvis Pad iPad-mic question) with the same Whisper model as the "Hey Jarvis" listener.
Prints the text.  Run from the server folder:  .venv\Scripts\python.exe pad_transcribe.py <file>"""
import sys

import listen

listen.load_models()
import soundfile as sf
import numpy as np

audio, sr = sf.read(sys.argv[1], dtype="float32", always_2d=True)
audio = audio.mean(axis=1)
if sr != 16000:                                   # simple resample to 16 kHz
    idx = np.arange(0, len(audio), sr / 16000).astype(int)
    audio = audio[idx[idx < len(audio)]]
print(listen.transcribe(audio).strip())
