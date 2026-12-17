"""📚 Organise a lecture's Anki deck by the pad quiz each card came from (Alex 2026-11-01: "each chunk has subdecks with the quiz
names and even the label hunt names so I can just jump to it... do the quiz for chunk 1 then jump to the anki").  Claude

  <deck>::03 <chunk>::1 🧸 Vocab · 2 🧠 Competency checks · 3 ⚡ One-liners · 4 📝 Chunk quiz · 5 ✨ Deeper (higher-order) · 6 🎯 Label Hunt
A card goes under the FIRST pad quiz (in his order) whose questions it covers. One AnkiConnect "multi" call (one batched change).
_cut extras stay where they are.
  python anki_by_quiz.py "<lecture folder>" "<prefix>"
"""
import json
import re
import sys
from pathlib import Path

from pad_to_anki import anki

SUB = {"v": "1 🧸 Vocab", "ck": "2 🧠 Competency checks", "ol": "3 ⚡ One-liners", "cq": "4 📝 Chunk quiz"}
ORDER = ["v", "ck", "ol", "cq"]


def main(folder, prefix):
    lec = Path(folder).resolve()
    mp = json.loads((lec / "build" / f"{prefix} anki map.json").read_text(encoding="utf-8"))
    deck = mp["deck"]
    cut = set(mp.get("cut", []))
    chunk_decks = {int(re.match(r"(\d+)", d.rsplit("::", 1)[1]).group(1)): d for d in anki("deckNames")
                   if d.startswith(deck + "::") and d.count("::") == deck.count("::") + 1 and re.match(r"\d+ ", d.rsplit("::", 1)[1])}
    target = {}                                            # note id -> subdeck
    for n in mp["notes"]:
        if n["note"] in cut or n.get("chunk") not in chunk_decks: continue
        kinds = [re.match(r"[a-z]+", c).group(0) for c in n.get("covers", []) if re.match(r"[a-z]+", c)]
        k = next((x for x in ORDER if x in kinds), None)
        target[n["note"]] = f"{chunk_decks[n['chunk']]}::{SUB[k] if k else '5 ✨ Deeper (higher-order)'}"
    info = anki("notesInfo", notes=list(target)) if target else []
    groups = {}
    for nt in info:
        if not nt: continue
        cur = anki  # noqa
        groups.setdefault(target[nt["noteId"]], []).extend(nt["cards"])
    for d in chunk_decks.values():                          # 🎯 Label Hunt subdeck -> numbered so it sorts last
        old = f"{d}::🎯 Label Hunt"
        cards = anki("findCards", query=f'"deck:{old}" -"deck:{old}::*"')
        if cards: groups.setdefault(f"{d}::6 🎯 Label Hunt", []).extend(cards)
    # cards still sitting directly in a chunk deck that aren't cut extras -> leave them (unknown source)
    actions = [{"action": "createDeck", "params": {"deck": d}} for d in groups] + \
              [{"action": "changeDeck", "params": {"cards": c, "deck": d}} for d, c in groups.items()]
    anki("multi", actions=actions)
    for d in chunk_decks.values():                          # drop the now-empty old Label Hunt deck
        old = f"{d}::🎯 Label Hunt"
        if old in anki("deckNames") and not anki("findCards", query=f'"deck:{old}"'):
            anki("deleteDecks", decks=[old], cardsToo=True)   # empty (checked above), so nothing is lost
    print(f"{sum(map(len, groups.values()))} cards into {len(groups)} quiz subdecks under {deck}")
    for d in sorted(groups): print(f"  {d.split('::', 3)[-1]}: {len(groups[d])}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
