# 🗂️ How to organize everything (the way Alex's setup works)

A predictable folder layout is what lets your AI find things fast, months later, even after its chat memory resets.
Set this up on day one.

## 1. 🏢 "Claude Office" on the Desktop: the AI's home base
Make a folder on the Desktop called **`Claude Office`** (call yours "Ai-Chan Office" if you like). It holds the AI's working notes and everything about your life admin:

```
Desktop/Claude Office/
  README.md                ← what's in here, one line per folder
  HANDOFF - for the next AI.md   ← current state of every system + where things live (keep it updated!)
  TOOLS - how the AI controls Anki, Chrome and the PC.md
  STUDY PIPELINE - how to build a lecture.md   ← your study preferences, prompts, scripts
  Study/        ← study tools, question banks, shared study files, builders (e.g. Jarvis Notes builder)
  Admin/        ← school forms, IDs, letters (sensitive: keep it local)
  Email/        ← drafts, email logs
  Health/       ← sleep journal, med trackers
  Plans/  Reports/  Projects (parked)/  …
```
- Also keep one **"START HERE - AI guide"** file on the Desktop that points to every guide. Any AI (or a fresh chat) reads it first.
- Keep **one private file the AI must never open**, e.g. `Documents/Private - logins (not for AI).txt`. Tell your AI the rule in its memory.
- The AI's **memory** (one-fact-per-file notes) lives in its own memory folder. Claude Office holds the *documents*, memory holds the *facts and rules*. Both link to each other.

## 2. 🎓 Course folders: one tidy tree per course
```
Desktop/<semester>/<course>/
  general/            ← syllabus, course scripts, logs
  _Announcements/     ← saved Brightspace announcements
  _Brightspace index (date).md   ← every Brightspace item → where it is on the PC
  week 1/
    TBL-1 <topic>/            ← one folder per lecture, named "<SESSION>-<N> <topic>"
      <professor's slides>.pdf (+ .pptx)
      <lecture> transcript.txt
      Recording/              ← downloaded lecture videos (mp4)
      * practice.txt / * handout.txt   ← converted docx resources
      build/                  ← the AI's working files (crops, json)
      <prefix> ai slides (one-shot, dark, with writing space).pdf
      Jarvis Notes - <COURSE> <LEC>.pdf
    _zip/                     ← the raw "Download week" zip from Brightspace
  week 2/ …
```
**Rules that help:**
- **One folder per lecture,** named the way the schedule names it ("TBL-13", "ILS-9", "DSA-6"), so "make notes for TBL-14" always finds the right folder.
- **Keep the original files** and put AI-made files next to them with clear suffixes: `(one-shot, dark, with writing space)`, `Jarvis Notes - …`.
- **The AI keeps a `_Brightspace index` file** listing every course item and where it was saved. It makes "did we get everything?" a 10-second check.
- **Before editing any file, make a dated backup copy** (`name.bak-1204`). It saved Alex's setup many times.
- Don't keep important work in temp/scratch folders. They get wiped.

## 3. 📥 Getting Brightspace files in (see `3 - Study pipeline/HOW TO - Brightspace…`)
1. Each week: **Download the whole week** (Content → Week N → Download), and unzip into `week N/_zip`.
2. The AI sorts each file into its lecture folder, converts `.pptx` → PDF and `.docx` → text, and grabs the Panopto recordings and transcribes them.
3. It updates the `_Brightspace index` and checks the course again for late uploads (new files often appear the day before class).

## 4. 📒 Making it all show up on the Jarvis Pad
- The pad shows **one root folder** (`ROOT` in `pad_server.py`), plus everything inside it.
- To show several courses without moving them, add **folder links (junctions)** inside the root. Windows, in an admin-free command prompt:
  ```
  mklink /J "<pad root>\CVP (cardio)" "C:\Users\<you>\Desktop\<semester>\cvp"
  ```
  Now `CVP (cardio)/week 5/TBL 13/…` appears in the pad's 📁 file browser. (`pad_server` uses `abspath`, so linked folders are allowed.)
- **Games** go in the pad's `Games/` folder (served at `/games/...`). **Live animated notes** go in `Games/jarvis_notes/` plus an entry in `Games/jarvis_notes/index.js`, so they appear in the file browser next to their lecture.
- New PDFs show up in the file browser automatically (it refreshes each time you open it).
- The pad saves your ink, stickies, notes and quiz results in its own `data/` folder. **Back that folder up**: it's all your work.

## 5. 🧭 Naming cheat sheet
| Thing | Name it like |
|---|---|
| Lecture folder | `TBL-14 Alveolar gas exchange` |
| AI slides | `cvp tbl 14 ai slides (one-shot, dark, with writing space).pdf` |
| Jarvis Notes | `Jarvis Notes - CVP TBL-14.pdf` (+ live `Games/jarvis_notes/cvp_tbl14.html`) |
| Transcript | `TBL-14 <topic> transcript.txt` |
| Backup | `file.ext.bak-MMDD` |
| Shared-with-friends files | `Claude Office/Study/Shared with classmates/` (only things that are OK to share: never graded quiz/exam questions) |
