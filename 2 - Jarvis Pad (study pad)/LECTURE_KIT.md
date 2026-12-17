# 🎒 Lecture Kit: Alex's standard for every lecture on Jarvis Pad

Alex set this on 2026-10-21 ("you kind of know the direction I want to go"). When a new lecture lands on the pad, build **all of this** without asking. The gold-standard example is TBL-8 (`hdm/week 3/3 Wednesday/TBL-8/`).

## Per chunk ("Chunk N of M")

| Where | What | Script (TBL-8 version) |
|---|---|---|
| Chunk start | 📌 chunk pin | `pad_tbl8.py` |
| Chunk start, +0.08 | 🎯 **Big-idea note**: the concept or logic the teacher wants (table + 🪝 hook), beyond flashcards | `tbl8_big_ideas.py` |
| Chunk start, +0.16 | 🧸 **Vocab quiz**: term → meaning MCQs plus 3 reverse questions. Write the terms yourself if the slides have no vocab table. | `tbl8_vocab_quizzes.py` |
| Chunk end | ⚡ **High-yield one-liners note** | `tbl8_oneliner_quizzes.py` |
| Chunk end | ⚡ **One-liner quiz** | `tbl8_oneliner_quizzes.py` |
| Chunk end, x 0.86 | 🧠 **Competency-check quiz**: application questions | `tbl8_competency_quizzes.py` |
| Chunk end | 📝 **Chunk quiz**: "the thing at the end", with an answer KEY you write and verify | `pad_tbl8.py` |

Also add a 💡 note for anything big and conceptual in the middle of a chunk, even when it isn't on the slide.

## Every quiz item

- `why`: the short answer reason (already standard).
- 👶 `baby`: plain-words explanation with an everyday analogy, shown after every answer.
- 🪤 `traps`: a list aligned with the choices. For each wrong choice: "Tempting because <the real mix-up>, but <why wrong>". It shows when he picks that choice, and the other traps sit in a collapsible list.
- Generate both with: `python add_traps.py "data/quizzes/quiz_<lecture>_*.json"`
  - Uses OpenRouter Sonnet 5.5, about $1 per lecture.
  - Skips items that already have `baby`, so it's safe to re-run after adding quizzes.
  - Spot-check a few for accuracy. The cheap DeepSeek model made medical mistakes.

## Rules

- Marks JSON stays ASCII (`json.dumps` default); pin only through `pad_annotate.py --add`.
- Scripts are re-runnable and skip anything already pinned.
- Clamp post-it y to ≤ 0.92.
- Quiz answer positions vary; no "all A" keys.

## Repeats (a one-time fix, NOT a standard step)
TBL-8 used the older ChatGPT slides, not the one-shot AI slides, so its 4 quizzes per chunk overlapped heavily. On 2026-10-22, `dedupe_quizzes.py tbl8 4 5 6 7 8 9 10` merged chunks 4-10 into chunk quiz + "🧠 extras". Backups are in data/quiz_bak_dedupe/.
Alex: "hopefully just a one-time thing." Don't run it by default. Use it only if a lecture's quizzes clearly repeat each other again.

## ⚠️ Alex's verdict (2026-10-22): keep THIS order, nothing else
Per chunk: 1) 🧸 vocab → 2) 🧠 competency checks (the deck's own check prompts as MCQs) → 3) ⚡ one-liners note + quiz → 4) 📝 the deck's own chunk quiz.
- **Don't add case or application quizzes, and don't add "word ladder" quizzes.** He disliked both: unfamiliar words in third-order questions just burn his time. Keep questions close to the deck's own wording.
- For decks with no quizzes: `make_chunk_vocab.py` (vocab) + `make_classic_kit.py "<pad path>" PREFIX "NAME" N` builds steps 2–4 from the deck text.
  - Use `STARTFIX=1:<0-based page>` if chunk 1's start is caught by the roadmap.
  - `ONLY=1,8` reruns just those chunks.
- OpenRouter key has a spend limit (hit 2026-10-22 → 402 errors). Keep `max_tokens` small. `TRAPS_MODEL=anthropic/claude-haiku-5.5` is the cheap fallback for add_traps.

## 💡 Note style rule (Alex 2026-11-10)
"Over the top" notes by default: custom SVG diagrams/graphs (render + look before pinning), 🧸 baby-mode story, a table, word origins + hook, ⭐ clinical/exam tie-in, competency-check answers, notebook one-liner. Never text-only.
