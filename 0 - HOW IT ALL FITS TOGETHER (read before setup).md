# 🧩 How it all fits together (read this before setting anything up)

## The big idea: one always-on home PC, reached from anywhere
Jarvis isn't an app you open now and then. It's **a home PC that stays on all the time** and runs everything: the AI, the voice, the Jarvis Pad server, alarms and reminders. You reach it from wherever you are:

```
             🏠 Home PC (always on)
   AI (Claude Code) · Jarvis Pad server · voice/avatar · alarms
          ▲                         ▲
          │ Tailscale (private)     │ Discord
          │                         │
   📱 iPad / ✍️ drawing pad /    💬 your phone, anywhere:
   💻 laptop: open Jarvis Pad,   "remind me…", "make notes for
   write on slides, quizzes      TBL-14", "call me", pictures
```

- **Jarvis Pad is built for writing by hand:** an **iPad with an Apple Pencil**, or a **drawing tablet** (e.g. a Huion pen tablet) on the PC. A mouse works, but the pen is the point.
- **Tailscale** links your iPad or laptop to the home PC privately, so the pad works at school, in the library, anywhere, as if you were home. Only *your* devices can reach it.
- **Discord** is your remote: message your AI from your phone and it does the job on the home PC, then answers you (pictures and files included).

## ✅ Recommended setup order (especially if you're not "tech-y")
Do these **first**. After that, your AI can set up almost everything else **for you**.

1. **Home PC + Claude Code (or your AI agent).** Keep the PC on and plugged in, and turn off sleep (or use the small keep-awake script).
2. **Give the AI computer and Chrome access:**
   - computer and terminal access, so it can install things, edit files and run scripts;
   - **Claude in Chrome**, so it can download your course files, look things up and click through websites with *your* logins (you log in; it never types your passwords).
3. **Discord bridge** (`HOW TO - connect your AI to Discord and Chrome.md`), so you can talk to it from your phone.
4. **Tailscale** on the PC, iPad and laptop, so the pad and games reach you anywhere (`HOW TO - share games to your phone with Tailscale.md`).

👉 **Then just ask your AI:** "Set up the Jarvis Pad from this package", "set up the voice", "organize my courses like the guide". It can read these guides and do the installs, path changes and testing itself, and only ask you for the parts that need you (logins, keys, approving things).

## Where to go next
- `START HERE - paste this to a new Claude.md`: the first message for your AI
- `HOW TO - organize your files…`: the Claude Office + course folders + pad layout
- `2 - Jarvis Pad/CHEAT SHEET…` and `STICKY NOTE TYPES…`: using the pad
- `READ ME FIRST.md`: what every folder is
