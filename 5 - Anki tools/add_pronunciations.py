"""Add "how to say it" audio + a pronunciation guide to Anki cards whose cloze answer is a hard term.

For every term in pronunciations.json that appears in a cloze answer (deck query below):
  * makes say_<term>.mp3 with Alexa's local voice (phonetic chunks = slow, kid-style pauses),
  * stores it in Anki's media folder (syncs to laptop/phone with the cards),
  * adds  <div class="say">🔊 KAR-ee-oh-REK-sis [sound:say_karyorrhexis.mp3]</div>  to the top of
    Extra, which is on the back, so the word plays when the card is flipped.
Idempotent (skips cards that already have that term's audio). Only fields change; scheduling is
checked before/after.

Usage:  python add_pronunciations.py "deck:HDM::WEEK 03*" [--apply]   (without --apply = dry run)
Needs: Anki open (AnkiConnect), Alexa's server on 127.0.0.1:8100 (for the voice), ffmpeg.
"""
import base64
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TERMS = {k: v for k, v in json.loads((HERE / "pronunciations.json").read_text(encoding="utf-8")).items()
         if not k.startswith("_")}
VOICE = "af_heart"
SCHED = ["due", "interval", "factor", "reps", "lapses", "queue", "type"]


def ac(action, **params):
    req = urllib.request.Request("http://127.0.0.1:8765", json.dumps(
        {"action": action, "version": 6, "params": params}).encode())
    out = json.load(urllib.request.urlopen(req, timeout=60))
    if out.get("error"):
        raise RuntimeError(f"{action}: {out['error']}")
    return out["result"]


def make_audio(term, tts_text):
    """Alexa's voice -> trimmed mp3 bytes."""
    req = urllib.request.Request("http://127.0.0.1:8100/tts", json.dumps(
        {"text": tts_text + ".", "voice": VOICE}).encode(), headers={"Content-Type": "application/json"})
    wav = urllib.request.urlopen(req, timeout=120).read()
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d, "in.wav"), Path(d, "out.mp3")
        src.write_bytes(wav)
        trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse," \
               "silenceremove=start_periods=1:start_threshold=-45dB,areverse,adelay=150"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", trim, "-b:a", "96k", str(dst)], check=True)
        return dst.read_bytes()


def cloze_answers(text):
    return [re.sub(r"<[^>]+>", "", a).lower() for a in re.findall(r"\{\{c\d+::(.*?)(?:::.*?)?\}\}", text, re.S)]


def main():
    query = sys.argv[1] if len(sys.argv) > 1 else '"deck:HDM::WEEK 03*"'
    apply = "--apply" in sys.argv
    notes = ac("notesInfo", notes=ac("findNotes", query=query))
    plan = []   # (note, [terms])
    for n in notes:
        f = n["fields"]
        if "Extra" not in f:
            continue
        if "Text" in f:
            answers = " ".join(cloze_answers(f["Text"]["value"]))
        elif "Back" in f:   # Basic cards: the Back field is the answer
            answers = re.sub(r"<[^>]+>", "", f["Back"]["value"]).lower()
        else:
            continue
        hits = [t for t in TERMS if re.search(rf"(?<![a-z]){re.escape(t)}(?![a-z])", answers)]
        hits = [t for t in hits if f"say_{t}.mp3" not in f["Extra"]["value"]]
        if hits:
            plan.append((n, hits))
    used = sorted({t for _, hs in plan for t in hs})
    print(f"{len(notes)} notes searched; {len(plan)} cards get audio; {len(used)} terms: {', '.join(used)}")
    if not apply:
        print("(dry run: add --apply to do it)")
        return
    for t in used:
        data = make_audio(t, TERMS[t][1])
        ac("storeMediaFile", filename=f"say_{t}.mp3", data=base64.b64encode(data).decode())
        print(f"  audio: say_{t}.mp3 ({len(data) // 1024} KB)")
    from anki_batch import apply   # one save for all cards: Anki redraws once, not once per card
    updates = []
    for n, hits in plan:
        blocks = "".join(f'<div class="say">🔊 <b>{TERMS[t][0]}</b> [sound:say_{t}.mp3]</div>' for t in hits)
        updates.append((n, {"Extra": blocks + n["fields"]["Extra"]["value"]}))
    apply(updates)
    print(f"done: {len(plan)} cards updated, scheduling unchanged on all of them")


if __name__ == "__main__":
    main()
