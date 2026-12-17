# 📱 Share games Ai-Chan makes to your phone (Tailscale)

Goal: Ai-Chan builds a study game (one HTML file) on the PC and sends a friend a link on Discord. He taps it on his phone and plays, even away from home.

## One-time setup (about 10 minutes)
1. Install **Tailscale** on the PC and on the phone (free personal plan). Sign in to **the same account** on both.
2. On the PC, make a games folder, e.g. `C:\AiChan\games\`.
3. Serve that folder locally. Either:
   - `python -m http.server 8200 --directory C:\AiChan\games`, or
   - reuse the Jarvis Pad server, which already serves its `Games` folder at `/games/...`.
4. Give it a private HTTPS address **only your own devices can open**:
   `tailscale serve --bg 8200`
   Tailscale prints a URL like `https://YOUR-PC.YOUR-TAILNET.ts.net/`.

## Every time Ai-Chan makes a game
1. She saves it as `C:\AiChan\games\<name>.html`.
2. She sends the friend the link on Discord: `https://YOUR-PC.YOUR-TAILNET.ts.net/<name>.html`
3. They tap it on their phone (with Tailscale on) and plays. 🎮

## Keep it safe
- **`tailscale serve`** = only devices signed in to **your** Tailscale can open it. Use this one.
- **`tailscale funnel`** = **anyone on the internet** with the link can open it. Only use it for something you truly want public, and never on a folder holding private files.
- Serve **only the games folder**, not your whole drive or a server with private endpoints.
- The PC has to be on (and awake) for the link to work. Jarvis keeps a small "keep awake" script for this.

## Tips for games that work well on a phone
- **One self-contained HTML file** (CSS, JS and pictures inside it) is the easiest thing to share.
- Make buttons big (at least 44 px), test at phone size before sending, and save progress in `localStorage`, so a reload doesn't lose your place.
- Ai-Chan should open the game herself and **check that it works before sending the link**.
