"""Say It for Image Occlusion cards: a row of tap-to-play pronunciation buttons on the back.

An IO note's Back Extra is shared by all of its cards, so instead of auto-playing every label
(that would read the whole figure each flip), each label gets a small 🔊 button you tap.
Labels come from the note's Comments ("Target labels: {...}" or "c1 = X; c2 = Y").
Hard words use pronunciations.json; shorthand uses add_say_it_phrases.speak().

Usage: python add_say_it_io.py "<anki query>" [--apply]
"""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_pronunciations as ap      # noqa: E402
import add_say_it_phrases as sp      # noqa: E402

MARK = "say-io"


def labels(comments):
    c = re.sub(r"<[^>]+>", " ", comments)
    m = re.search(r"Target labels:\s*(\{.*?\})", c)
    if m:
        try:
            return [v for _, v in sorted(json.loads(m.group(1)).items(), key=lambda kv: int(kv[0]))]
        except ValueError:
            pass
    m = re.search(r"Answers? by cloze number:\s*(.+?)(?:\.\s|$)", c)
    if m:
        return [x.strip() for x in m.group(1).split("|") if x.strip()]
    m = re.search(r"Answer:\s*(.+?)\.(?:\s|$)", c)
    if m:
        return [m.group(1).strip()]
    return [x.strip() for x in re.findall(r"c\d+\s*=\s*([^;]+)", c)]


def main():
    query = sys.argv[1]
    apply = "--apply" in sys.argv
    notes = ap.ac("notesInfo", notes=ap.ac("findNotes", query=query))
    todo = []
    for n in notes:
        f = n["fields"]
        if "Back Extra" not in f or MARK in f["Back Extra"]["value"]:
            continue
        labs = [l for l in dict.fromkeys(labels(f.get("Comments", {}).get("value", ""))) if l]
        if labs:
            todo.append((n, labs))
    print(f"{len(todo)} IO notes get Say It buttons, {sum(len(l) for _, l in todo)} labels")
    if not apply:
        for n, labs in todo[:8]:
            print("  ", n["noteId"], " | ".join(f"{l} -> {sp.speak(l)}" for l in labs))
        return
    made, updates = set(), []
    for n, labs in todo:
        btns = []
        for lab in labs:
            voice, shown = sp.speak(lab), sp.guide(lab)
            fn = "say_p_" + hashlib.md5(voice.encode()).hexdigest()[:10] + ".mp3"
            if fn not in made:
                ap.ac("storeMediaFile", filename=fn, data=base64.b64encode(ap.make_audio(lab, voice)).decode())
                made.add(fn)
            btns.append(f'<span class="say-btn" onclick="new Audio(\'{fn}\').play()" '
                        f'style="display:inline-block;margin:3px;padding:3px 9px;border:1px solid #888;border-radius:12px;cursor:pointer">'
                        f'🔊 {shown}</span>')
        if len(labs) == 1:   # one label on this note: plays on flip, like regular Say It
            block = f'<div class="say say-io">🔊 <b>{sp.guide(labs[0])}</b> [sound:{fn}]</div>'
        else:
            block = f'<div class="{MARK}" style="margin:6px 0">🔊 <b>Say It</b> (tap a label):<br>{"".join(btns)}</div>'
        updates.append((n, {"Back Extra": block + n["fields"]["Back Extra"]["value"]}))
    from anki_batch import apply   # one save at the end: Anki redraws once
    apply(updates)
    print(f"done: {len(todo)} notes, {len(made)} new clips, scheduling unchanged")


if __name__ == "__main__":
    main()
