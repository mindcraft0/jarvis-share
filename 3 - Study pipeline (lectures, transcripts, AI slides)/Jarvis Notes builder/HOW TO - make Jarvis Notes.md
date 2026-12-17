# How to make Jarvis Notes (and Live Notes)

Alex asked for this guide on 12/4/2026 so any future Jarvis can repeat it.

## What Alex might say

- "make Jarvis Notes for TBL-14"
- "make a PDF of the notes for this TBL"
- "do the notes thing for ILS-9"
- "make the live / animated notes for …"

All of these mean: build **both versions** below for that lecture.

## The two versions

| Name | What it is | Where it lives | How Alex opens it |
|---|---|---|---|
| 📘 **Jarvis Notes** (PDF) | The whole lecture as concept cards, a cram table, and a 6-question 🧠 mini-check on the last page. Has a ✍️ writing strip on the right. | `cvp/week N/<lecture>/Jarvis Notes - CVP <LEC>.pdf` | Pad 📁 file browser, like any PDF |
| 🎞️ **Live Notes** (animated HTML) | The same cards, but the diagrams move where motion helps. Has a ✍️ strip that scrolls with the page. | `hdm/week 3/General/Games/jarvis_notes/<slug>.html` | Pad 📁 file browser → the 🎞️ row in the lecture folder. It opens **on the page** like a PDF (not a sticky). |

### Every card has (the over-the-top format)
- A custom SVG diagram, or a real graph with axes.
- 🧸 A baby-mode story.
- A comparison table.
- 🪝 A word origin and mnemonic.
- ⭐ "How it's tested".
- (From now on) 🌉 a bridge line linking it to another lecture that shares the mechanism.

## Steps (about 15–20 minutes per lecture, mostly agents working in parallel)

### 1. Gather the source text
Extract the slide text (pymupdf) into a scratch txt, with `--- page N` markers. Include:
- the professor's slides PDF (the source of truth);
- the AI deck if one exists;
- transcripts (`*transcript.txt`);
- application exercises, handouts, practice questions and essential notes from Brightspace.

If something only comes as a .pptx, convert it first: `cvp/general/pptx2pdf.py in.pptx out.pdf`.

### 2. Agent 1 writes the notes
Use a general agent, about 5 minutes. It writes two files:
- `<lec>_body.html`, made only of body fragments:
  - `<section class="intro">` (the big picture plus a map SVG);
  - 12–18 `<section class="card">`, each with `h2`, `p.src`, `div.fig` (ONE inline SVG, viewBox about 0 0 640 300, transparent background, text #eef0f4, accents #4fc3f7 #ff7a59 #ffd54f #2fbf71 #c084fc, font ≥13, no animation), `p.baby`, `table`, `p.hook`, `p.star`;
  - a final `⚡ One-page cram` card.
- `<lec>_quiz.json`: `{"title":"🧠 <LEC> mini-check","items":[6 × {q, choices[4], a, why, traps[one per choice, "" for the right one], hook}]}`.

Tell the agent:
- slides win any conflict;
- flag places where the slides contradict themselves;
- cover every application exercise question.

Full prompt examples: the TBL-10 and TBL-13 agent briefs. The outputs are in `examples/`.

### 3. Agent 2 animates
Copy `<lec>_body.html` to `<lec>_body_anim.html`, changing **only the SVGs**:
- Use SMIL or scoped CSS keyframes.
- Animate **only where motion teaches**: processes, flows, cycles, before→after. Alex's rule: "not everything needs an animation".
- Aim for about 6–9 animated figures.
- Add a `<p class="anim">🎞️ What's moving: …</p>` caption under each one.
- Keep the physiology correct, and keep labels static.

### 4. Build the PDF
```
python make_jnotes.py <lec>_body.html "CVP TBL-14 <topic>" "C:/Users/YOU/Desktop/OMS semester 1/cvp/week N/<lecture>/Jarvis Notes - CVP TBL-14.pdf"
```
This prints the page count. The dark pages have the writing strip, via headless Chrome.

### 5. Build the live page
```
python make_jnotes_live.py <lec>_body_anim.html "CVP TBL-14 <topic>" cvp_tbl14
```
Then **add an entry** to `Games/jarvis_notes/index.js` so it shows in the pad file browser:
```
{"path": "CVP (cardio)/week N/<lecture folder>/Live Jarvis Notes - CVP TBL-14.html", "game": "jarvis_notes/cvp_tbl14.html"}
```
The path has to sit inside the lecture's pad folder (`CVP (cardio)/…` is the junction to `cvp/`).

### 6. Pin the mini-check on the PDF's LAST page
- Copy the quiz to `D:/Projects/study-pad/data/quizzes/<slug>.json`.
- Add a mark `{"t":"quiz","file":"<slug>.json","label":"🧠 <LEC> mini-check","x":0.4,"y":0.12,"w":0.14}` to `data/marks/md5("<pad rel path>|<last page>")[:16].json`.

`pad_quiz.py --pin-…` also works, but it **pops the quiz open right away**. Avoid that while Alex is in class.

### 7. Check, then open it for him
1. Render 2–3 PDF pages to PNG and look at them: SVG overlaps, cut-off text.
2. Open the live page at iPad size (1180×820) and look at 2 animated cards.
3. Open it for him: `pad_goto.py "Jarvis Notes - CVP TBL-14" 1`. Adding `--game jarvis_notes/cvp_tbl14.html` opens the live version on the page instead.

## How the pieces work (in case something breaks)

**`Games/jarvis_ink.js`**: the see-through drawing layer on live pages.
- The canvas is screen-sized, because iOS can't handle a page-tall canvas. Strokes are stored in page coordinates relative to the width.
- Ink and scroll position are saved in localStorage per page (`jink:` and `jscroll:`). Server sync (`/api/jink`) is not built yet, so iPad ink and PC ink stay separate.
- On the pad, the **pad's own top toolbar** drives it: pen colours, highlighter, eraser and ↶ undo; any other tool scrolls. The ink's own ✏️ bar is hidden inside the pad.
- Tap-through: a quick tap on a link or button presses it; a stroke longer than 6 px draws.

**`pad.html`** (backup `.bak-1204live`):
- `loadLive()` reads `index.js`. `openLive()` swaps the PDF viewer for the live iframe. `liveClose()` puts it back.
- `pad.live` in localStorage makes a reload return to the live page.
- ▲▼ and the page counter step through the cards (each section counts as a page).
- The toolbar bridge is its own `<script>` block at the end of the file. Don't put code inside the `<script src=seed_garden.js>` tag, because a script with a `src` ignores its inline code.

**Built so far:** TBL-10 (PDF + live, not animated), TBL-13 (PDF + live + animated).
