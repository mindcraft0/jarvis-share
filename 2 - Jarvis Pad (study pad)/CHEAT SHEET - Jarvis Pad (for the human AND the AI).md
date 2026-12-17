# 📒 Jarvis Pad cheat sheet

The pad is a web app (`pad_server.py` + `pad.html`). It shows your PDFs, lets you write on them with a pen, and lets your **AI put things on the page**: quizzes, notes, stickers, drawings and games, all from small Python scripts.

## Run it
- `python pad_server.py` → open `http://127.0.0.1:8130` (PC), or your Tailscale `https://…ts.net` address (iPad).
- `ROOT` (in `pad_server.py`) = the folder of PDFs it shows. The `Games/` folder is served at `/games/<file>`.
- Everything the pad saves lives in `data/`: ink, marks (stickies), notes, quizzes, quiz results, notebooks.

---

## 🧑 For the human: what's on screen
| Control | What it does |
|---|---|
| 📁 file button (top left) | Folder browser with recent files and search. 🎞️ rows = live animated notes. |
| ▲ / ▼ and "3 / 21" | Previous/next page and the page counter |
| Pen colours, 🟨 highlighter, 🩹 tape, 🧽 eraser, laser, T text | Draw on the page. Tape covers words; tap it to peek. |
| ✋ move | Move, resize or delete Jarvis's stickies and pictures |
| ↶ ↷ | Undo / redo |
| Zoom window | Write big in a strip; it lands small on the page (like GoodNotes) |
| ⭐ / circled **?** (draw it) | "Explain this here" → the AI pins a 💡 note right at that spot |
| Circled **Q** (draw it) | "Quiz me on this" → the AI pins a quiz there |
| 🏷️ dock stickers | Drag onto the page; each has a job ("Explain like I'm 5", "Make Anki cards", "Draw a diagram"…). ⚙️ picks them. |
| 🎤 Ask Jarvis | Talk or type a question about the page |
| 🔥 High-yield mode | ◀ ▶ only stop at the high-yield stickies |
| 📓 Notebook | One notebook per PDF; the AI adds full notes there too |
| Stickies on the page | 🟨 quiz · 📝 note (blue) · 🎮 game (purple) · 🃏 flash cards (lilac) · 🔗 match · 🔢 Order Up · 🎯 Label Hunt · ✏️ Draw It |
| 🌱 pot (bottom left) | Grows as you answer quizzes. Full bloom → planted in 🌼 Garden Walk. |
| Huion/pen buttons | Upper = undo, lower = scroll mode (change in `pad.html`) |

---

## 🤖 For the AI: how to drive the pad
Paths are **relative to ROOT** (e.g. `CVP (cardio)/week 5/TBL 13/Notes.pdf`), or a search word for `pad_goto`.
Page coordinates are **fractions**: x 0→1 left→right, y 0→1 top→bottom.

| Job | Command |
|---|---|
| **Open a PDF and page** | `python pad_goto.py "<path or search word>" 5` |
| …and a game on top | add `--game "<file in Games/>" --label "Name" [--full]` |
| …a live notes page *as the page* | `--game "jarvis_notes/<slug>.html"`. It must be listed in `Games/jarvis_notes/index.js`. |
| **What is the human looking at?** | read `data/latest.json` (path, page, ⭐ spot) and `data/latest.png` (a picture of the page) |
| **Quiz** (pops up within ~3 s and pins a 🟨 sticky) | `python pad_quiz.py quiz.json --pin-path "<pdf>" --pin-page 3 --pin-x .84 --pin-y .12` |
| quiz.json format | `{"title":"…","items":[{"q":"…","choices":["…","…","…","…"],"a":0,"why":"…","traps":["","why B tempts",…],"hook":"…","img":"/media/x.png"}]}` |
| **Note** sticky (📝) | `python pad_note.py "💡 Title" note.html --path "<pdf>" --page 3 --x .84 --y .2`. The HTML can use `<h4> <table> <div class="hook">`, inline SVG, `<img src="/media/…">` |
| Add to a note | `python note_append.py …` (answer a question asked inside a note) |
| **Notebook** entry | `python nb_add.py --path "<pdf>" --page 3 --title "…" --html-file entry.html` |
| **Draw on the page** (purple layer) | `python pad_annotate.py '[{"t":"circle","x":.4,"y":.5,"r":.05},{"t":"arrow","x1":.2,"y1":.8,"x2":.4,"y2":.58},{"t":"text","x":.05,"y":.85,"s":"label"},{"t":"box","x":.1,"y":.1,"w":.2,"h":.1}]' --add`. ⚠️ Without `--add` it **replaces all** your marks on that page, quiz stickies included. |
| Picture on the page | `pad_annotate.py --img file.png --x .6 --y .2 --w .3 --cap "text" --add` |
| **Stickers** | `python pad_sticker.py --path "<pdf>" --page 3 check_mark_button:.86:.84 party_popper:.92:.7` |
| **Flash cards** | `python pad_flash.py deck.json --pin-path "<pdf>" --pin-page 3`, with deck = `{"title":"…","cards":[{"front":"…","back":"…","extra":"…"}]}` |
| **Draw It** (human draws, AI grades) | `pad_drawit.py` |
| **Picture game** across a lecture | `pad_picgame.py` |
| **Written reply** in the 💬 panel (read aloud on the iPad) | `python pad_reply.py "text"` |
| **Alarm** pop-up | `python pad_alarm.py "Time for class!" --level light --at 12:35` (`nuclear` = loud) |
| **Show math** in the 🧮 calculator | `pad_calc.py` |
| Game sticky without the script | add `{"t":"game","file":"x.html","label":"…","x":.8,"y":.05,"w":.17}` to `data/marks/<md5("path|page")[:16]>.json` |

### Events the pad sends to the AI (they land in the inbox file)
- `"via":"pad"`: Ask Jarvis (text, plus a picture of the page in `image`)
- `"via":"pad-lookup"`: a circled-? → make a 💡 note at the ⭐ spot plus a notebook entry (no voice reply)
- `"via":"pad-quiz"`: a circled-Q → make a quiz and pin it at the ⭐
- `"via":"pad-sticker"`: a dock sticker with a job (its message is in `sticker_msg`)
- `"via":"pad-quiz-ask"`: "Send to Jarvis" on a quiz question (explain it)

Each event carries a `reply_with` hint. Follow it.

### Rules that keep it nice
- **Look at your work before saying "done":** render SVGs and notes, and screenshot at iPad size.
- Use `--add` with `pad_annotate` unless you really mean "wipe this page's marks".
- **Batch big changes.** Don't hammer the pad (or Anki) with one save per item while the human is studying.
- Quiz traps are **per choice** (an array the same length as `choices`, with `""` for the right answer).
- Notes are "over the top": a diagram or graph, a baby-mode story, a table, word origins, a hook, and how it's tested.
- See `LECTURE_KIT.md` for building a whole lecture's kit: vocab, checks, one-liners and chunk quizzes.
