"""Say It for Basic cards whose answer is short (<=5 words): audio for the core answer, one batched save.

Usage: python add_say_it_basic.py "<anki query>" [--apply]
"""
import base64
import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_pronunciations as ap   # noqa: E402
import add_say_it_phrases as sp   # noqa: E402
from anki_batch import apply      # noqa: E402


def main():
    query, go = sys.argv[1], "--apply" in sys.argv
    plan = []
    for n in ap.ac("notesInfo", notes=ap.ac("findNotes", query=query)):
        f = n["fields"]
        if "Back" not in f or "Extra" not in f or "say_" in f["Extra"]["value"]:
            continue
        ans = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&nbsp;", " ", f["Back"]["value"])).strip().rstrip(".")
        ans = re.split(r"[.;:]\s|\s\(", ans)[0].strip()      # core answer, before any explanation
        if ans and len(ans.split()) <= 5:
            plan.append((n, ans))
    print(f"{len(plan)} basic cards get Say It")
    if not go:
        for n, a in plan[:10]:
            print("  ", a, "->", sp.speak(a))
        return
    made, updates = {}, []
    for n, ans in plan:
        voice, shown = sp.speak(ans), sp.guide(ans)
        fn = "say_p_" + hashlib.md5(voice.encode()).hexdigest()[:10] + ".mp3"
        if fn not in made:
            ap.ac("storeMediaFile", filename=fn, data=base64.b64encode(ap.make_audio(ans, voice)).decode())
            made[fn] = 1
        updates.append((n, {"Extra": f'<div class="say">🔊 <b>{shown}</b> [sound:{fn}]</div>' + n["fields"]["Extra"]["value"]}))
    apply(updates)
    print(f"done: {len(updates)} cards in one save, {len(made)} clips, scheduling unchanged")


if __name__ == "__main__":
    main()
