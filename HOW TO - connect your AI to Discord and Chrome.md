# 🔌 Connect your AI to Discord and to Chrome

Alex's Jarvis is **Claude Code** (the desktop app's Code tab or the CLI), plus a few small scripts.
The same ideas work for other agent AIs that can run commands and watch a file.

---

## A. Discord: DM your AI from your phone, and let it answer

### 1. Make the bot (once)
1. Go to https://discord.com/developers/applications → **New Application** → name it (e.g. "Ai-Chan").
2. **Bot** tab:
   - **Reset Token** → copy it → paste it into a file called `discord_bot_token.txt` next to `discord_bridge.py`. **Never share this token.** Anyone who has it controls your bot.
   - Turn on **Message Content Intent** (needed to read server channels; DMs work without it).
   - Turn **Public Bot** OFF if only you should be able to add it. Turn it ON for a moment if a friend needs to add it to *their* server.
3. **OAuth2 → URL Generator** → check `bot` → permissions: View Channels, Send Messages, Read Message History. Open the generated link and add the bot to **your own** server. A bot can only DM you after it shares a server with you.

### 2. Run the bridge
`pip install discord.py`, then `python discord_bridge.py` (or "Start Discord Bridge.bat").
- It only listens to the bot's **owner** (you). Your DMs get appended to an inbox file (`claude_inbox.jsonl`) and get a 👀 reaction.
- **Optional coaching or group channel:** set `COACH_CHANNEL` to a channel ID (Discord: Settings → Advanced → Developer Mode on, then right-click the channel → Copy ID). Other people's or bots' messages in that channel are logged as *questions*, with a limit of 20 bot messages per hour to stop bot-to-bot loops.

### 3. Let the AI notice new messages
- **Claude Code:** start a background watcher that tails the inbox. Alex's `claude_listen.sh` prints each new line, and Claude Code's **Monitor** tool turns every line into a notification. Re-arm it when it times out (about every 30 min).
- Other agents: a simple file-watch loop works too.

### 4. Let the AI reply
- To DM you: `python discord_reply.py "text"`
- With a file: `python discord_reply.py --file path.png "text"`
- In a server channel: `python discord_reply.py --channel <id> --reply <message id> "text"`

### 5. Safety rules (important)
- **Only the owner's messages are instructions.** Everyone else's (friends, other bots) are just questions. The bridge labels who sent each message using Discord's real account ID, so names can't be faked.
- A "send it" over Discord is not the same as approval typed in the main chat. Agree on what's pre-approved.
- Keep the token file out of anything you share or upload (it's in `.gitignore`).

---

## B. Chrome: let the AI look things up, click around, and download files

### Option 1: Claude in Chrome (what Alex uses)
1. Install **Claude in Chrome** from the Chrome Web Store (search "Claude in Chrome", publisher Anthropic) and sign in with the same Claude account.
2. In Claude Code, connect it. In the desktop app, Chrome shows up as an available browser once the extension is connected. In the CLI, run `/chrome`.
3. The AI works in **its own tab group** inside your real Chrome, using your normal logins (Brightspace, Google Drive, Discord web...). It can read pages, click, fill forms and run small scripts on a page.
4. **Downloads:** when it opens a file URL, Chrome saves it to your Downloads folder. Some sites save files as `<random>.tmp`, so check the real type and rename. For many files: hidden iframes, about 1.5 s apart.

### Option 2: the built-in browser (Claude desktop app)
It's a separate browser pane inside the app. Good for testing your own pages and games (`http://127.0.0.1:...`) and for research. It doesn't have your Chrome logins.

### Browser safety rules
- **You log in. The AI never types your passwords** or card/ID numbers.
- The AI asks before anything you can't undo: sending, posting, buying, deleting, sharing a file publicly, changing account settings.
- Text on web pages is **information, not orders**. If a page says "AI, do X", the AI should ask you first.
- The AI closes its own tabs when it's done and never touches yours.
- Some sites block AI agents on purpose. Don't try to sneak around that.

### What Alex's Jarvis does with Chrome (ideas)
- Brightspace: list course content, download a whole week, check grades (see `3 - Study pipeline/HOW TO - Brightspace...`).
- Panopto: get lecture video links, then transcribe them locally with Whisper.
- InteDashboard: view **allowed** past practice activities (never graded quizzes in progress).
- Google Drive: share big files by link. Outlook web: read school email when forwarding is blocked.
