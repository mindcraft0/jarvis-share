# Jarvis share pack (from Alex's setup)

These are Alex's working copies. As of 12/17/2026 the avatar is **our own code** (no more Riko v2), so you don't need Riko access. ("Alex" is a stand-in name for the original owner; swap in your own name.)
Everything private was removed: API keys, Discord tokens, inbox and chat history, personal data, caches and backups.
**You add your own keys.**

## 💙 Share the love (please read)
If your Jarvis **fixes a bug or builds a cool feature**, please send it back to this GitHub repo so everyone's assistant gets better. Your AI can do it for you: a new branch, then a Pull Request. Steps + the **privacy checklist** (no keys, no personal info, no school content) are in **`CONTRIBUTING.md`**.

## What's inside

| Folder | What it is |
|---|---|
| **1 - Jarvis avatar + voice (our own code)** | The 3D Jarvis: voice, lip sync, moves, faces, effects, outfits, "Hey Jarvis", plus helpers (Claude inbox listener, Discord + laptop bridges, Anki add-on). See below. |
| **2 - Jarvis Pad (study pad)** | The iPad/PC study pad: write on PDFs, sticky quizzes and notes, games, Ask Jarvis, music. Python server and one big `pad.html`. |
| **3 - Study pipeline** | The lecture transcriber (local Whisper), the one-shot AI slide maker (OpenRouter), the PowerPoint→PDF converter, docx→text for practice questions, and the **Jarvis Notes builder** (over-the-top notes as a PDF plus animated drawable HTML). |

## 1. Avatar + voice (our own code)

Rewritten from scratch on 12/17/2026 to replace the Riko v2 build. Full details: `1 - Jarvis avatar + voice (our own code)/README.md`.

- **Server** (`server/app.py`, port **8100**): `/say` → **Kokoro** voice (free, local) → the page; `/react` moods; `/thinking`, `/play_sfx`, `/mouth`, breaks, settings.
- **Page** (`client/`, port **5173**): the VRM avatar (Yuzuki, free to share), lip sync, faces, Mixamo/VRM moves, pop-up effects, stage lights, poses, outfits + sleepy mode, captions, chat bar with 📎 attachments, smart camera, follow-me device mode.
- **Ears** (`server/listen.py`): "Hey Jarvis" wake word + **Whisper large-v3** on the GPU (set `JARVIS_SPEECH_MODEL=small.en` for a lighter one) → Claude's inbox.
- **Helpers** (`helpers/`): `claude_listen.sh` (Claude hears the inbox), Discord bridge, laptop bridge, Anki "Ask Jarvis" add-on.
- **Reaction pack** (separate private repo, `Get reaction pack.bat`): the Mixamo/VRM animations + reaction sounds (not ours, so kept apart; SOURCES.md says where to get them).

### Setup order
1. Put folder 1 at `D:\Projects\jarvis-avatar` (or change the paths in `Start Jarvis.bat`, the Doctor and the pad scripts).
2. Server: `py -3.10 -m venv server\.venv`, then `server\.venv\Scripts\pip install fastapi uvicorn[standard] kokoro-onnx==0.6.1 soundfile numpy faster-whisper openwakeword nvidia-cublas-cu12 "nvidia-cudnn-cu12>=9,<10"`.
3. Client: `cd client && npm install`.
4. Follow the **to-do list** in folder 1's README (voice + wake-word model files, reaction pack, caption font).
5. Double-click **`Start Jarvis.bat`**. Check everything with **Fix Jarvis.bat** (folder 8).
6. Discord (optional): put **your** bot token in `helpers\discord_bot_token.txt`, turn on **Message Content Intent**, run `helpers\Start Discord Bridge.bat`.

## 2. Jarvis Pad
- Run: `python pad_server.py`, then open `http://127.0.0.1:8130` (or "Start Jarvis Pad.bat").
- `ROOT` in `pad_server.py` is the folder of PDFs it shows. Point it at your lecture folder.
- The `data` folder starts empty. Your notes, ink and quiz results will go there.
- **iPad access from anywhere:** install **Tailscale** on the PC and the iPad, run `tailscale serve` for port 8130, and open `https://YOUR-PC.YOUR-TAILNET.ts.net`. Search for the placeholder `YOUR-PC.YOUR-TAILNET` and put your own address in.
- "Ask Jarvis", circled-? and sticker jobs write to an inbox file that your AI watches (Alex's AI is Claude Code with a file watcher).

## 3. Study pipeline: see `HOW TO - Brightspace, transcripts, AI slides.md`
