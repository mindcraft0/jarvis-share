from fastapi import FastAPI, Response
from pydantic import BaseModel
import subprocess
import tempfile
import os
from pathlib import Path

app = FastAPI()

SCRIPT_DIR = Path(__file__).resolve().parent

# Optional overrides (recommended):
# - set env var PIPER_MODEL to a full path to a .onnx model
# - or drop your voices under ./voices/
PIPER_MODEL_ENV = "PIPER_MODEL"
PIPER_SPEAKER_ENV = "PIPER_SPEAKER"

# If "piper" isn't found in PATH, put piper.exe next to this file.
PIPER_EXE = os.environ.get("PIPER_EXE", "piper")

# Specific model from user screenshot
PREFERRED_MODEL = "en_US-hfc_female-medium.onnx"

FEMALE_VOICE_HINTS = [
    "female",
    "amy",       # common en_US female voice
    "ljspeech",  # common female dataset voice
    "kathleen",
    "jenny",
    "arctic",    # sometimes includes female variants
]

class TTSReq(BaseModel):
    text: str

@app.get("/health")
def health():
    info = {"ok": True}
    try:
        info["model"] = str(resolve_model_path())
    except Exception as e:
        info["model_error"] = str(e)
    try:
        info["piper_exe"] = resolve_piper_exe()
    except Exception as e:
        info["piper_exe_error"] = str(e)
    speaker = os.environ.get(PIPER_SPEAKER_ENV, "").strip()
    if speaker:
        info["speaker"] = speaker
    return info

def cors_headers():
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
    }

@app.options("/api/tts")
def tts_options():
    return Response(content=b"", status_code=204, headers=cors_headers())

@app.post("/api/tts")
def tts(req: TTSReq):
    model_path = resolve_model_path()
    piper_exe = resolve_piper_exe()
    speaker = os.environ.get(PIPER_SPEAKER_ENV, "").strip()

    config_path = model_path.with_suffix(model_path.suffix + ".json")
    if not config_path.exists():
        config_path = model_path.with_suffix(".json")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
        out_wav = f.name

    try:
        cmd = [piper_exe, "--model", str(model_path)]
        if config_path.exists():
            cmd += ["--config", str(config_path)]
        if speaker:
            cmd += ["--speaker", speaker]
        cmd += ["--output_file", out_wav]
        
        try:
            p = subprocess.run(
                cmd,
                input=req.text.encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False
            )
        except FileNotFoundError:
            return Response(
                content=f"Error: '{piper_exe}' not found. Please extract the piper zip file into the server folder.",
                status_code=500,
                media_type="text/plain",
                headers=cors_headers()
            )

        if p.returncode != 0:
            err = p.stderr.decode("utf-8", errors="ignore")
            return Response(
                content=f"Piper error:\n{err}",
                status_code=500,
                media_type="text/plain",
                headers=cors_headers()
            )

        with open(out_wav, "rb") as f:
            wav_bytes = f.read()

        return Response(
            content=wav_bytes,
            media_type="audio/wav",
            headers=cors_headers()
        )

    finally:
        try:
            os.remove(out_wav)
        except:
            pass


def resolve_piper_exe() -> str:
    # 1. Check if piper.exe is in the same folder as this script
    local_exe = SCRIPT_DIR / "piper.exe"
    if local_exe.exists():
        return str(local_exe)

    # 2. Check if piper.exe is in a 'piper' subfolder (common when extracting zip)
    subfolder_exe = SCRIPT_DIR / "piper" / "piper.exe"
    if subfolder_exe.exists():
        return str(subfolder_exe)

    # 3. Fallback to PATH or config
    if PIPER_EXE and PIPER_EXE != "piper":
        return PIPER_EXE
    
    # If we get here, we haven't found it locally. 
    # We'll return "piper" and hope it's in PATH, but we should probably raise an error
    # if we want to be helpful.
    return "piper"


def iter_candidate_models():
    # Most people keep voices under ./voices; also check the script dir
    search_roots = [SCRIPT_DIR / "voices", SCRIPT_DIR]
    for root in search_roots:
        if not root.exists():
            continue
        for path in root.rglob("*.onnx"):
            yield path


def resolve_model_path() -> Path:
    override = os.environ.get(PIPER_MODEL_ENV, "").strip()
    if override:
        p = Path(override)
        if p.exists() and p.is_file() and p.suffix.lower() == ".onnx":
            return p
        raise FileNotFoundError(f"{PIPER_MODEL_ENV} points to missing/invalid .onnx: {override}")

    models = list(iter_candidate_models())
    if not models:
        raise FileNotFoundError(
            "No Piper .onnx voices found. Put voices under ./voices/ or set PIPER_MODEL to a .onnx path."
        )

    # 1. Check for the specific preferred model first
    for m in models:
        if m.name == PREFERRED_MODEL:
            return m

    # 2. Prefer female-ish voices by filename/path hints
    lowered = [(m, str(m).lower()) for m in models]
    for hint in FEMALE_VOICE_HINTS:
        for m, s in lowered:
            if hint in s:
                return m

    # Fallback: first model
    return models[0]

if __name__ == "__main__":
    import uvicorn
    print(f"Starting Piper TTS Server...")
    uvicorn.run(app, host="127.0.0.1", port=8000)
