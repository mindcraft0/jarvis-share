# 🟨 Every Jarvis Pad sticky note type

Each sticky is a "mark" in `data/marks/<md5("<pdf path>|<page>")[:16]>.json`, which holds a list of marks for that page.
Quiz-type stickies point at a JSON file in `data/quizzes/`. The pad (`pad.html`) renders them, and scores go to `data/quiz_results.jsonl`.
Position fields: `x`, `y` = the top-left corner as page fractions (0–1), `w` = width as a page fraction.

## The mark (what goes in the marks file)
```json
{"t": "quiz", "file": "my_quiz.json", "label": "🧠 TBL-13 mini-check", "x": 0.84, "y": 0.12, "w": 0.14, "kind": "flash"}
```
- `t` = `quiz` | `note` | `game` | `link` | `img`; plus ink marks: `text`, `circle`, `box`, `arrow`, `path`, `emoji` (stickers), `star`, `pin`.
- `kind` (optional) picks the colour and behaviour: see the table.

| Sticky | Colour / icon | Mark | File in data/quizzes (format below) | Made by |
|---|---|---|---|---|
| **Quiz** (multiple choice) | 🟨 yellow 🧠 | `t:"quiz"` | `{"title","items":[{q,choices,a,why,traps,hook,img,why_img}]}` | `pad_quiz.py` |
| **Match** (drag pairs) | 🟩 green 🔗 | `t:"quiz", kind:"match"` | `{"type":"match","title","pairs":[["term","definition"],…]}` | `pad_quiz.py` (detects `type:"match"`) |
| **Flash cards** | lilac 🃏 | `t:"quiz", kind:"flash"` | `{"type":"flash","title","cards":[{front,back,extra}]}` | `pad_flash.py` |
| **Say it** (answer out loud/typed, AI grades) | coral 🗣 | `t:"quiz", kind:"say"` | `{"type":"say","title","q","alt","key":[must-say points],"baby"}` | `say_cards.py <lesson slug>` |
| **Label Hunt** (labels taped over on the page) | orange 🎯 | `t:"quiz", kind:"io"` | `{"type":"io","pdf","page","items":[{q,choices,a,why, tape box}]}` | `6 - Extras/pad kit + games/redbox_tape.py` |
| **Picture Game** (all pictures of a lecture) | 🖼️ | `t:"quiz", kind:"picgame"` | `{"type":"picgame","pdf","items":[…boxes across pages]}` | `pad_picgame.py` |
| **Order Up!** (put steps in order) | teal 🔢 | `t:"game", kind:"order"` | `{"type":"order","title","prompt","steps":[in order],"whys":[…]}` | `6 - Extras/.../make_order_up.py` (engine: `Order Up.html`) |
| **Note** (rich HTML, diagrams) | 📝 blue | `t:"note", file:"<name>.json"` (in `data/notes/`: `{title, html, quizzes:[…]}`) | — | `pad_note.py`, `note_append.py` |
| **Sketch note** | 🗒 | `t:"note", kind:"sketch"` or `file:"sketch:…"` | — | the 🗒 button on the pad |
| **Draw It** (draw from memory, AI grades) | lime ✏️ | `t:"note", kind:"drawit"` | — | `pad_drawit.py` |
| **Game** (any HTML game) | purple 🎮 | `t:"game", file:"<file in Games/>"` (add `"full":true` to open full screen) | — | write the HTML into `Games/`, then add the mark (or `pad_goto.py --game`) |
| **Picture Drill** (image-occlusion style game) | 🦴 | `t:"game", kind:"drill"` | — | `make_picdrill.py "<pdf>" "<Name>" --pin-page …` |
| **Link** | 🌐 | `t:"link", url, label` | — | add the mark (e.g. a lecture video link on page 1) |
| **Picture** on the page | — | `t:"img", src:"/media/…"` | — | `pad_annotate.py --img` |
| **Stickers** | 3D emoji | `t:"emoji"` | — | `pad_sticker.py` |
| **Ink** (circles, arrows, text, boxes) | purple Jarvis layer | `t:"circle"/"arrow"/"text"/"box"` | — | `pad_annotate.py` (**use `--add`** so it doesn't wipe the page's marks) |

## The fields of a 🟨 quiz item (the most-used type)
```json
{"q": "A preemie has a ground-glass chest X-ray. Which surfactant component is lacking?",
 "choices": ["Phosphatidylcholine", "Sphingomyelin", "Triacylglycerol", "Cholesterol"],
 "a": 0,
 "why": "2–3 sentences: why the right answer is right.",
 "traps": ["", "why B tempts and why it's wrong", "…C…", "…D…"],
 "hook": "a short mnemonic",
 "img": "/media/figure.png",
 "why_img": "/media/diagram.svg",
 "hy": true}
```
- `a` = the index of the right choice. `traps` is **one string per choice**, with `""` for the right one.
- `hy: true` = 🔥 high-yield (shows up in 🔥 high-yield mode). `tag_hy.py` can mark these automatically.
- Put pictures in `data/media/` and refer to them as `/media/<file>`.
- `add_traps.py` fills in missing traps, baby-mode notes and hooks with a cheap model (pictures go to a vision model).

## Quick recipes for the AI
- **"Quiz me on this page"** → write the quiz JSON → `python pad_quiz.py q.json --pin-path "<pdf>" --pin-page N --pin-x .84 --pin-y .12`
- **"Explain this" (circled ?)** → note HTML (diagram + baby story + table + hook) → `pad_note.py "💡 Title" note.html --path … --page N --x <star.x+.02> --y <star.y>`, then `nb_add.py` for the notebook
- **"Make flash cards"** → `pad_flash.py deck.json --pin-path … --pin-page N`
- **"Make me a game"** → one self-contained HTML in `Games/` → add a `t:"game"` mark, or `pad_goto.py "<pdf>" N --game "<file>" --full`
- **A whole lecture kit** (vocab, checks, one-liners, chunk quizzes) → `6 - Extras/pad kit + games/make_pad_kit.py` (see `LECTURE_KIT.md`)
