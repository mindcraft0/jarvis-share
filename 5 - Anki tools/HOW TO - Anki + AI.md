# 🃏 Anki + AI (how Jarvis works with flashcards)

## Setup
1. **AnkiConnect** (free): in Anki, Tools → Add-ons → Get Add-ons → code **2055492159** → restart Anki.
   - It opens a local API at `http://127.0.0.1:8765` that scripts and the AI use. Anki has to be open.
2. **Ask Jarvis add-on**: copy the folder `1 - .../anki_addon_ask_jarvis` into Anki's add-ons folder (Tools → Add-ons → View Files). Set `inbox_path` in its `config.json` to *your* AI's inbox file.
   - Pressing its button on a card sends the card to your AI with an "explain + improve this card" prompt.

## The scripts
All of these talk to AnkiConnect. Change the paths and deck names at the top of each.

| Script | What it does |
|---|---|
| `anki_batch.py` | **Bulk edits in ONE request** (`apply([(note_id, {field: value}), ...])`). Use this for any change to more than a few cards. Saving cards one at a time makes Anki redraw after every save, which flickers constantly while you're studying. |
| `custom_study.py` | "Next batch": fills the Custom Study Session deck with the next ~10 red (missed or hard) cards from one lecture. |
| `add_pronunciations.py` + `add_say_it_*.py` | "Say It": text-to-speech pronunciation audio for hard terms (uses a local TTS voice), added to cards in a batch |
| `dedupe_say_it.py` | Removes duplicate "Say It" audio and phrases |
| `study_stats.py` | Reads Anki's review log: first look vs coming back, minutes per new card, and pace by day. Good for honest progress tracking. |
| `pad_to_anki.py` | Turns a lecture's Jarvis Pad quiz kit into Anki cards (cloze + basic, with figures) using a cheap model on OpenRouter |
| `pad_to_anki_schedule.py` | Unlocks cards based on pad quiz results: right first try = review soon; missed = new card; unanswered = stays suspended |
| `io_to_anki.py` | Image-occlusion cards from the pad's "Label Hunt" figures |
| `anki_by_quiz.py` / `trim_anki.py` | Organise cards into per-quiz subdecks and trim to the high-yield ones |

## Lessons that worked
- **Hand-picked "top 30" high-yield cards per lecture get finished.** 100–150 card decks often don't.
- **Batch all edits, ideally between study sessions,** never while the person is reviewing.
- Any card about a **picture** should get its explanation from a model that can **see** the picture.
- Keep the AI's card fixes small and helpful: better wording, a visual, a mnemonic, a word origin, the big picture.
- Never make cards from **graded** quiz or exam questions you're not allowed to share.
