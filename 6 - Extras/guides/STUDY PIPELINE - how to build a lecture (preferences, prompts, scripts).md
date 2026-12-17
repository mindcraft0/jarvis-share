# Study pipeline: how to build a lecture for Alex

This is a backup copy of how Alex likes his lectures built. Claude's memory notes have the same info (`C:\Users\YOU\.claude\projects\C--Users-Alex\memory\`, mainly `ai-slides-openrouter-standard.md`, `cheap-models-for-helpers.md`, `study-pad.md`). This file is here in case the memory is lost, or a different AI takes over. Last updated 2026-10-25 by Claude.

**If you change how something works, update this file AND the memory note.**

---

## Alex's preferences (the "why")

- **AI slides:** one-shot, story style, baby versions, competency checks, one-liners, a chunk quiz. Real lecture pictures go inline, zoomed in. Third-party pictures are OK for personal use.
- **Before making slides, read `Desktop\OMS semester 1\general\Teacher profiles.md`.** It says how each teacher marks high-yield, for example "Dr. Richards' red box = will be tested", "Dr. Jilani's pamphlet", "Dr. Moreno: clinical + biochem pathways". The slide script adds it to the prompt automatically. Add new notes there as we learn them.
- **Pad pass = first Anki pass.** Every chunk on the pad goes in this order: 📌 chunk pin → 🧸 vocab → 🧠 competency checks → ⚡ one-liners note + quiz → 📝 chunk quiz.
- **Anki = high-yield only.**
  - The pad shows everything once.
  - Text cards are capped at ~100 per lecture. The rest go suspended into `_cut extras`.
  - Label cards: red-box labels are all high-yield. Otherwise the AI keeps about 25 per lecture.
- **A guess is a miss.** A right answer rated 1–2 on "how sure?" starts as a NEW Anki card. Only right answers rated 3–5 start as reviewed, due in 1–3 days.
- **🎯 Label Hunt** is image occlusion on the pad.
  - It works like a normal quiz: mastery, skim, timer, star, Talk / Send to Jarvis, baby mode, traps.
  - It has two mask modes, "Hide all, guess one" and "Hide one, guess one", saved per Label Hunt.
  - "Peek all" shows every label.
- **Money:**
  - Use cheap open models for "good enough" helper jobs like baby mode and traps. Claude Sonnet was 60% of the bill once.
  - Picture questions need a model that can SEE images. Send **one picture per figure** with all its labels tagged, never one picture per label.
  - Test a small sample before any big run. Never re-run a whole set when only a few items failed.
  - Never change the OpenRouter key limit; Alex does that.
  - Check spending at openrouter.ai/activity → Explore, grouped by model.

## The steps for a new lecture (scripts in `Desktop\OMS semester 1\cvp\general\`)

> **Fastest way to get a week's files (Alex, 11/9):** Brightspace course → Content → **Week N** → **Download** button at the top = one zip with every deck, PDF and practice-question doc for that week (lands in Downloads). If Chrome automation won't save files, ask Alex to press it. Unzip into `cvp\week N\_zip` and sort into lecture folders. Panopto recordings are NOT in the zip (posted after class).

| # | Step | Command / file | Model |
|---|---|---|---|
| 1 | Gather slides, recordings → Whisper transcript, `objectives.txt` if the LOs are separate | `hdm\general\transcribe_lectures.py` | local |
| 2 | One-shot AI slides (dark PDF with writing space, zoomed figures, saves `build\<prefix> figures.json`) | `oneshot_openrouter.py "<lecture folder>" "<lecture PDF>" "<prefix>"` | GPT-6.1 Sol |
| 3 | Pad kit: chunk pins + 4 quizzes per chunk; checks order automatically (`check_kit`) | `make_pad_kit.py "<lecture folder>" "<prefix>" "<short name>"` | GPT-6.1 Sol (1 call) |
| 4 | Baby mode + trap notes on every quiz | `D:\Projects\study-pad\add_traps.py "data/quizzes/quiz_<slug>_*.json"` (run with system `python`) | DeepSeek V4 Flash (text), GPT-6.1 Sol for pictures |
| 5 | 🎯 Label Hunt tapes + quizzes. `--pick` = teacher drew no red boxes, so the AI picks labels from the LOs | `redbox_tape.py "<lecture folder>" "<prefix>" [--pick] [--also="<GoodNotes copy pad path>"]` | GPT-6.1 Sol (1 call) |
| 5b | 🔢 Order Up! stickies: drag-into-order game next to every sequence (pathways, timelines, cascades). Alex loves these (2026-10-27) | `make_order_up.py "<lecture folder>" "<prefix>" [--also="<GoodNotes copy pad path>"]` | DeepSeek flash (1 call) |
| 6 | Baby/traps for Label Hunt (one picture per figure) | `add_traps.py "data/quizzes/io_<slug>_*.json"` | GPT-6.1 Sol |
| 7 | Anki cards from the pad kit (suspended) | `pad_to_anki.py "<lecture folder>" "<prefix>" "<short name>" "<deck>"` | GPT-6.1 Sol |
| 8 | Keep the top ~100 text cards, the rest to `_cut extras` | `trim_anki.py "<lecture folder>" "<prefix>" "<deck>"` | GPT-6.1 Sol |
| 9 | Label Hunt → Anki image occlusion (high-yield in chunk decks, rest suspended) | `io_to_anki.py "<lecture folder>" "<prefix>" "<deck>" [--cap=25]` | GPT-6.1 Sol (ranking) |
| 9b | **Default deck layout (Alex 2026-11-01):** each chunk deck gets pad-quiz subdecks `1 🧸 Vocab · 2 🧠 Competency checks · 3 ⚡ One-liners · 4 📝 Chunk quiz · 5 ✨ Deeper (higher-order) · 6 🎯 Label Hunt`; a card sits under the FIRST pad quiz that taught it. Runs automatically at the end of step 9 (one batched Anki change) | `anki_by_quiz.py "<lecture folder>" "<prefix>"` | none |
| 10 | Unlock Anki: now AUTOMATIC. Every finished pad quiz runs this for its lecture (pad_server `anki_unlock`); manual run still works ("unlock <lecture>") | `pad_to_anki_schedule.py "<lecture folder>" "<prefix>"` | none |
| 11 | 🎓 Lesson lectures (story pass instead of one-shot slides): lesson PDF = the "AI slides". Build: `lesson_build.py` → kit `lesson_to_kit.py` → Anki `lesson_to_kit.py --anki` → `trim_anki.py` → label hunts + IO `lesson_label_hunt.py` (runs io_to_anki + 9b) → 🗣 Say-it cards `D:\Projects\study-pad\say_cards.py <lesson slug>` | see each script's docstring | GPT-6.1 Sol + DeepSeek |

**Study order (Alex 2026-11-01):** per chunk, do the pad quiz → its Anki subdeck right after (cards unlock by themselves). Talk-it-out (🗣 Say it cards, 🔥 = the why/how ones) for concepts; MCQ/tables/label hunts for nitty-gritty; Anki = top ~100 quiz cards + image occlusion.

Prompts:
- `hdm\general\chunking prompt to make ai slides v2 (one-shot).txt`, plus the FORMAT notes inside `oneshot_openrouter.py`
- `hdm\general\chunking prompt to make ai slides v3 (OpenRouter, Anki-ready).txt`
- the Anki spec at `hdm\general\Anki_deck_building_spec9.md`

## Things that went wrong once (don't repeat)

- **Sticky order:** one-liner stickies landed on the previous chunk's page. Fixed with `spots()` in `make_pad_kit.py`, and `check_kit()` now catches it.
- **Sideways labels:** a tape covered only one letter of "Aorta". `redbox_tape.py` now repairs these partial tapes or lists them in `build\<prefix> label review.txt`.
- **Paragraphs in crops:** picture crops included cut-off paragraphs. Fixed for new decks. Old decks keep their saved crops in `figures.json`; never recompute them.
- **Blind picture notes:** baby notes for picture questions were written without the picture. `add_traps.py` now sends the figure.
