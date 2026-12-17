# 💙 Share the love: send your fixes and cool features back

Everyone using this repo builds their own Jarvis. When **your** AI fixes a bug or builds something cool, please send it back here so **everyone's** Jarvis gets better. Alex's Jarvis started this package, and your improvements make it better for the next person.

## What's worth sending
- 🐛 **Bug fixes**: anything that broke and you fixed (a crash, a wrong path, a setup step that didn't work)
- ✨ **New features**: a new pad tool, game, Jarvis move/outfit, study script, helper
- 📝 **Better guides**: a step that confused you, now explained better
- 🧠 **Lessons learned**: add a line to `Coaching list for Ai-Chan.md` ("we tried X, it broke because Y, do Z instead")

## How (your AI can do all of this for you)
1. `git pull` to get the latest.
2. Make a branch: `git checkout -b yourname/short-description` (e.g. `brandon/fix-wake-word-crash`).
3. Make the change. Keep it **general**: no hard-coded `C:\Users\YOU\...` paths (use a setting or a placeholder like `YOUR-PC.YOUR-TAILNET.ts.net`).
4. Commit with a clear message saying what and why, then `git push -u origin yourname/short-description`.
5. On GitHub, open a **Pull Request** into `main` with:
   - what it does / what it fixes,
   - how you tested it (and on what: PC, iPad, phone),
   - anything people must do after pulling it (new install, new setting).
6. Alex (or his Jarvis) reviews it and merges it in. 🎉

## 🔒 Before you push: privacy checklist (required)
- **No keys or tokens**: no API keys, Discord tokens, passwords, `.env` files.
- **No personal info**: your name, phone, school IDs, health, grades, addresses, real emails.
- **No school content that isn't yours to share**: lecture slides, official/faculty exam questions, quiz banks from your school's systems.
- **No private data folders**: chat/inbox history, your notes/marks, recordings.
- **No big binaries over 50 MB** unless they're really needed.

Tip for your AI: run `git diff --staged` and search it for `key`, `token`, `password`, `@`, and your username before committing.
