# 🤖 Jarvis share: build your own AI study assistant

A care package of everything Alex's Claude ("Jarvis") built: a 3D avatar assistant with a voice, a pen-based study pad, a lecture → notes pipeline, Anki tools, alarms, and more.

**Private repo, for invited friends only.** As of 12/17/2026 the avatar is **our own code** (the old Riko v2 build is gone), so no Riko access is needed. Animations + reaction sounds come from the separate private **jarvis-reaction-pack** repo.

> 👤 **"Alex"** in these files is a stand-in name for the original owner; personal details were removed. Swap in your own name.

## How to start
1. Clone this repo (or download the ZIP).
2. Open Claude Code in the folder.
3. Paste in **`START HERE - paste this to a new Claude.md`**. Claude reads everything, asks you a few questions, and builds your setup step by step.

## What's inside
| Folder | What it is |
|---|---|
| `0 - HOW IT ALL FITS TOGETHER` | The big picture, read first |
| `1 - Jarvis avatar + voice (our own code)` | 3D avatar, voice, "Hey Jarvis", effects, outfits + helpers (Claude listener, Discord/laptop bridges, Anki add-on) |
| `2 - Jarvis Pad` | iPad pen study pad: notes, quizzes, stickers on your lecture PDFs |
| `3 - Study pipeline` | Lectures → transcripts → AI slides / notes |
| `4 - Life helpers` | Alarms, sleep routine, phone, email helpers |
| `5 - Anki tools` | Anki add-on + helper scripts |
| `6 - Extras` | Games and misc tools |
| `7 - Voice servers` | Piper + Kokoro local text-to-speech |
| `8 - Startup + reconnect` | Jarvis Doctor, boot scripts, fixing things after a restart |

## Not included (make your own)
- API keys / bot tokens (OpenRouter, Discord, etc.) → put them in your own `.env`
- `node_modules` → run `npm install` in the avatar's `client` folder
- Paths like `C:\Users\YOU\...` point to Alex's PC → Claude will change them for you

## 💙 Share the love
Fixed a bug or built something cool? Please send it back with a Pull Request so everyone's Jarvis gets better. See **[CONTRIBUTING.md](CONTRIBUTING.md)** (includes the privacy checklist).

## 📜 License
Free to use, change and share under the **[MIT License](LICENSE)**.

**A friendly note (not required):** if you build something with this, I'd love a shout-out like "based on jarvis-share by mindcraft0" with a link back here. You don't have to, it just makes my day. :)

Third-party pieces keep their own licenses: the Yuzuki avatar model (VRoid Hub license by Tovie, redistribution allowed) and the Kenney sound effects (CC0, see `client/public/sfx/kenney/`).
