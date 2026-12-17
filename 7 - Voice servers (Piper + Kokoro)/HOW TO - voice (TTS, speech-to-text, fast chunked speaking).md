# 🗣️ Voice: text-to-speech, speech-to-text, and speaking fast in chunks

## Where the code is
| Piece | Location | What it does |
|---|---|---|
| **Chunked speaking** ⚡ | `1 - …/server/routes/puppet.py` | Splits the reply into **sentences** and voices each one as soon as it's ready, so she starts talking after the *first* sentence instead of waiting for the whole answer. Emotes/moves (`<emote:…>` tags) attach to the sentence that follows them. A quick "ooh, good question" ack can cut in at the next sentence break. |
| **Kokoro TTS** (main voice) | `1 - …/server/tts/kokoro.py` | Free, local, about 1 s to first audio, 54 voices (Alex uses `bf_isabella`). Set `tts_backend: kokoro` + `kokoro_voice` in `character_config.yaml`. |
| **Piper TTS** (fast backup voice) | `1 - …/server/tts/piper_exe.py` and `7 - …/piper_tts_server/` | Tiny and very fast (about 0.9 s). `piper_server.py` runs a small HTTP TTS server on **port 5002**, which alarms and other scripts use to speak without the avatar. |
| GPT-SoVITS / Fish | `server/tts/sovits.py`, `fish.py` | Riko's original voice-clone options. Heavier. Needs `PYTHONUTF8=1` or it outputs silence. |
| **Speech-to-text** | `1 - …/server/asr/` (`transcribe.py`, `vad.py`, `recorder.py`, `browser_mic.py`) | Local **faster-whisper** with Silero VAD (detects when you stop talking). No Groq key needed. `browser_mic.py` takes audio from the web page or iPad mic. |
| Wake word | `server/asr/wake_recorder.py` + `4 - …/wake word/` | openWakeWord ("alexa" / "hey jarvis"), tuned with `wake_calibrate.py` |
| Whisper server for phone calls | `4 - …/phone/asr_server.py` | The same Whisper, as an HTTP server on port 8140 |

## Model files (not in the zip: download them)
- **Kokoro:** get `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the **kokoro-onnx GitHub releases** (thewh1teagle/kokoro-onnx), and `pip install kokoro-onnx`. Put the paths in `character_config.yaml`.
- **Piper:** download `piper_windows_amd64.zip` from the **rhasspy/piper GitHub releases** plus a voice (`.onnx` + `.json`, e.g. `en_US-…-high`) from the Piper voices page. Alex used `cori-high`. Point `piper_server.py` at them (see its README).
- **faster-whisper** downloads its model by itself the first time (`small` or `medium` is a good balance; `large-v3` with a GPU).

## Speed tips that worked
- **Chunk by sentence** (already in `puppet.py`). This is the biggest win for "she answers instantly".
- Keep the TTS model **warm** (loaded once and reused); the first call is always slower.
- Kokoro and Piper on CPU are fine. Whisper is much faster on an NVIDIA GPU (CUDA 12).
- Measured on Alex's PC: Piper 0.9 s · Kokoro 1.0–1.2 s · GPT-SoVITS (warm) 1.35 s to first audio.
