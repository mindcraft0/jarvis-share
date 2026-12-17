"""Transcribe lecture recordings locally with Whisper large-v3 on the RTX 3060.

Usage (PowerShell or Git Bash):
  "C:\\Users\\YOU\\Desktop\\ai wifu\\riko_project\\.venv\\Scripts\\python.exe" transcribe_lectures.py <audio files...> [--prompt-file vocab.txt] [--out-dir DIR]

Examples:
  ... transcribe_lectures.py "week 2/1 Monday/TBL-4/Recording/lecture.m4a"
  ... transcribe_lectures.py *.m4a --prompt-file "week 2/1 Monday/TBL-4/vocab.txt"

Output: "<audio name> transcript.txt" next to each file (or in --out-dir), one line per segment:
  [mm:ss] text      ([h:mm:ss] after one hour)
See "how to transcribe lecture recordings.txt" in this folder for the full workflow.
"""
import os, sys, time, argparse

# ctranslate2 needs CUDA 12 DLLs (cublas64_12.dll, cudnn64_9.dll). The system has CUDA 13 only,
# so borrow the CUDA 12 DLLs bundled with PyTorch in the GPT-SoVITS venv.
CUDA12 = r"C:\Users\YOU\Desktop\grape ai chat test\riko_project_patreon-main\GPT-SoVITS\.venv\Lib\site-packages\torch\lib"
if os.path.isdir(CUDA12):
    os.add_dll_directory(CUDA12)
    os.environ["PATH"] = CUDA12 + ";" + os.environ["PATH"]

from faster_whisper import WhisperModel

def ts(s):
    return f"{int(s//3600)}:{int(s%3600//60):02d}:{int(s%60):02d}" if s >= 3600 else f"{int(s//60):02d}:{int(s%60):02d}"

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+")
ap.add_argument("--prompt-file", help="text file of lecture vocabulary (< ~200 words) to prime spelling")
ap.add_argument("--out-dir")
ap.add_argument("--model", default="large-v3")
a = ap.parse_args()
prompt = open(a.prompt_file, encoding="utf-8").read().strip() if a.prompt_file else None

t0 = time.time()
model = WhisperModel(a.model, device="cuda", compute_type="float16")
print(f"model {a.model} ready in {time.time()-t0:.0f}s", flush=True)
for f in a.files:
    t = time.time()
    segs, info = model.transcribe(f, language="en", beam_size=5, vad_filter=True,
                                  initial_prompt=prompt, condition_on_previous_text=False)
    base = os.path.splitext(os.path.basename(f))[0]
    out = os.path.join(a.out_dir or os.path.dirname(os.path.abspath(f)), f"{base} transcript.txt")
    with open(out, "w", encoding="utf-8") as w:
        w.write(f"{base} (transcribed from {os.path.basename(f)} with Whisper {a.model})\n\n")
        for s in segs:
            w.write(f"[{ts(s.start)}] {s.text.strip()}\n")
    print(f"done {base}: {info.duration/60:.0f} min audio in {(time.time()-t)/60:.1f} min -> {out}", flush=True)
print(f"ALL DONE in {(time.time()-t0)/60:.1f} min")
