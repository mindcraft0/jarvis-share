# Jarvis Avatar (own code)

A from-scratch replacement for the Riko v2 avatar, written for Jarvis. **Fully ours**: no Riko code. Riko v2 was only used as a reference for *behaviour*.
Runs **beside** the current Jarvis without touching it (different ports).

| Piece | Port | Status |
|---|---|---|
| Avatar page (Vite) | **5273** | Stage 1 ✅ |
| Server (/say, /tts, /stop, WS) | **8200** | Stage 2 ✅ |

## 🟢 How it fits together
**Start Jarvis.bat** runs the server on **8100** and the page on **5173**. Claude's inbox/heartbeat/break files live in `helpers/` (claude_listen.sh, the Discord bridge and the laptop bridge read/write them there). Jarvis Doctor (folder 8) checks and restarts all of it.

## ✅ To-do for a new setup: download these yourself (personal-use files are never in this repo)
Some things Jarvis uses are free for **personal use only**, so each person downloads their own copy. Nothing breaks without them: Jarvis falls back to a plain version.

- [ ] **Caption font: Ballmain** (by Aveni Letter Type, free for personal use). Download from [FontSpace](https://www.fontspace.com/ballmain-font-f120836) or [DaFont](https://www.dafont.com/aveni-letter-type.d11038), then put `Ballmain.otf` in `client/public/local-only/`. Without it, captions use a regular rounded font.
- [ ] **Reaction pack (animations + sounds, all coordinated)**: run **`Get reaction pack.bat`**. It downloads the separate PRIVATE repo [mindcraft0/jarvis-reaction-pack](https://github.com/mindcraft0/jarvis-reaction-pack) (ask Alex for an invite): every Mixamo/VRM move and every reaction sound, plus REACTIONS.md (what fires together) and SOURCES.md (where each file came from, to download your own). Kept apart on purpose: those files aren't licensed for sharing, so if that repo ever comes down, this project isn't affected. The choreography itself (moves + faces + emoji effects + lights + sound timing) is in THIS repo.
- **Click squeak: included!** `client/public/sounds/squeak.wav` is Alex's own squeaky toy (his recording, free to share). Want your own? Record one at `http://127.0.0.1:5173/squeak-recorder.html`.
- [ ] **Voice model** (Kokoro, free): `kokoro-v1.0.onnx` + `voices-v1.0.bin` into `D:\Local voice\kokoro\` (or change `MODEL_DIR` in `server/app.py`).
- [ ] **Wake-word models** (openWakeWord, free for non-commercial use): `hey_jarvis_v0.1.onnx`, `melspectrogram.onnx`, `embedding_model.onnx` into `server/models/` (the `openwakeword` pip package can download them).

## Run
Double-click **Start Jarvis Avatar (new).bat** (server + page), or by hand:
```
cd D:\Projects\jarvis-avatar\client
npm install   (first time)
npm run dev   -> http://127.0.0.1:5273
```
URL options: `?frame=full|upper|face`, `?anim=Waving` (plays once after load), `?transparent` (for embedding), `?model=/models/X.vrm`.
Browser console: `__jarvis.play('Waving')`, `__jarvis.frame('face')`, `__jarvis.life.enabled.blink=false`.

## Stages
1. ✅ Load Yuzuki, idle animation (own Mixamo retarget), blink, breathing, eye movement, framing, one-shot moves.
2. ✅ Server on 8200: `/say` → Kokoro (local) → WebSocket → queued audio + own adaptive lip sync + captions. `/stop`, `/tts`, `/health`. Tags parsed and passed along (used in stage 3).
3. ✅ Faces (face.js: smooth, hold or while-talking, damps blink + lip sync so they don't stack), `<emote:X>`/`<expr:Y>` tags with fuzzy move names (server/moves.py), `.vrma` + `.fbx` moves, `/react` moods (fire, big_fire, struggle, recovered, break, done) + manual `{emote, expression}`, skipped while she talks, `/animations`.
4. ✅ (4a) Pop-up effects (sparkle, fire, confetti, sweat, gloom, anger, zzz, surprise, relief, hearts), stage lights (spotlight, gold, pink, blue, sleepy, party, angry, flash), thinking bubble, hand-built poses (thumbs_up, heart_hands, bicep_heart, count_1-5, count_to_3/5, air_quotes, scratch_head), reaction sounds (Kenney CC0 + local-only meme clips). ✅ (4b) outfits = models (`?model=office|gym|sundress|v2|current`, remembered per device, 10 PM-6 AM → pajamas) + our wardrobe code (recolours, glasses, tattoo, nightcap, `?outfit=`), sleepy mode (`?sleepy=on`: night dim, droopy eyes, yawns, floating Z's).
5. ✅ Jarvis Pad protocol (src/pad.js: ping/pong, bubble, captions, read-aloud mouth flap, music-mode mic sleep, pen), follow-me device mode (server/device_mode.py), "Hey Jarvis" listener (server/listen.py + src/mic.js: wake word → Whisper → inbox, follow-up window, push-to-talk, barge-in, echo guard).
6. Side-by-side test, then swap ports.

## Assets
- `public/models/Yuzuki_office.vrm`: Yuzuki by Tovie (VRoid Hub), license: redistribution + modification allowed, no credit required. Modified by us (outfit, proportions, expressions).
- `public/animations/mixamo/*.fbx`: Mixamo (Adobe): **do not commit to a public repo**; download your own (see the animation guide in jarvis-share).

## Libraries
three.js, @pixiv/three-vrm, @pixiv/three-vrm-animation, Vite: all MIT.

## Talk to her (stage 2)
```
curl -X POST http://127.0.0.1:8200/say -H "Content-Type: application/json" -d "{\"text\":\"<expr:happy> Hi there!\"}"
curl -X POST http://127.0.0.1:8200/stop
```
Tap the page once so the browser allows audio. `?nocaps` hides captions; `?server=http://host:8200` points at another server.
Server setup (first time): `py -3.10 -m venv server\.venv` then `server\.venv\Scripts\pip install fastapi uvicorn[standard] kokoro-onnx==0.6.1 soundfile numpy`. Voice model files: `D:\Local voice\kokoro`.

## Moves + moods (stage 3)
```
curl -X POST http://127.0.0.1:8200/say   -d "{\"text\":\"<emote:wave><expr:happy> Hi!\"}" -H "Content-Type: application/json"
curl -X POST http://127.0.0.1:8200/react -d "{\"mood\":\"fire\"}" -H "Content-Type: application/json"
curl -X POST http://127.0.0.1:8200/react -d "{\"emote\":\"peace\",\"expression\":\"joy\"}" -H "Content-Type: application/json"
```
Move names are fuzzy (`wave`, `thumbs up`, `bow`, `dance`...; aliases in `server/moves.py`). Faces: happy, sad, angry, surprised, relaxed, sleepy, yawn (+ aliases like joy, mad, tired). VRMA files go in `client/public/animations/vrma/` (git-ignored, see the animation download guide).

## Effects (stage 4)
```
POST /react {"fx": "confetti"}            POST /react {"light": "party", "hold_ms": 4000}
POST /react {"fx": "pose:heart_hands:5"}   POST /thinking  /  POST /thinking_off
POST /play_sfx {"audio_path": "/sfx/kenney/powerUp7.ogg"}
```
Sounds: `SOUND_STYLE` in server/app.py = mix | cute | meme | off. Kenney sounds (CC0) can be shared; `sfx/meme`, `sfx/dance`, `sfx/cry` are personal-use and git-ignored.

## "Hey Jarvis" listener (stage 5)
The page streams its mic (echo-cancelled, 16 kHz) to `ws://…:8200/mic` only on the device follow-me says is on. Wake word = openWakeWord `hey_jarvis` (models in `server/models/`; **CC BY-NC-SA: personal, non-commercial use**). Speech-to-text = faster-whisper.
Lines go to `server/inbox.jsonl` (set `JARVIS_INBOX` to the real Claude inbox at the switch-over). `JARVIS_HEARTBEAT` = the file Claude's listener touches (otherwise she shows "Claude isn't connected").
Test without a mic: `server\.venv\Scripts\python.exe server\tests\listen_test.py [--ptt]`. Page option `?nomic` never touches the microphone.

### 💡 If Jarvis is too heavy for the PC
The listener uses **Whisper large-v3 on the graphics card**, the same model the old Jarvis used (best accuracy, ~3 GB of GPU memory). If things get slow or laggy, switch to a lighter model, no code change needed. Set the env var before starting the server:
| `JARVIS_SPEECH_MODEL` | Runs on | Memory | Accuracy |
|---|---|---|---|
| `large-v3` (default) | GPU | ~3 GB | best |
| `large-v3-turbo` | GPU | ~1.6 GB | almost as good, faster |
| `small.en` | CPU | none on GPU | OK; struggles more with medical words |
(If the GPU isn't available it falls back to `small.en` automatically.)

## 🧰 helpers/ (ours, moved here from the old build)
| File | What |
|---|---|
| `claude_listen.sh` | Claude's inbox listener: Claude runs it (Monitor) to hear "Hey Jarvis", pad, Discord and typed messages |
| `discord_bridge.py` / `discord_reply.py` / `Start Discord Bridge.bat` | DM your Discord bot -> Claude's inbox; Claude replies with discord_reply.py (`pip install discord.py`, put YOUR bot token in `discord_bot_token.txt`) |
| `jarvis_bridge.py` / `jarvis_reply.py` | laptop link over Tailscale (port 8110) |
| `anki_addon_ask_jarvis/` | the Anki add-on (reactions, Ask Jarvis, card audio) |
| `jarvis_art/` | Jarvis's Discord avatar pictures |
| `keep_awake.py` | stop the PC sleeping during long jobs |
`docs/` = the outfit + pose guides from the old build (file paths in them point at the old Riko folders; the code now lives in `client/src/outfit/wardrobe.js` and `client/src/poses.js`).

## 🧭 Setup notes from the first friend install (Sonia, 12/17: thank you!)
- **Your name:** "Alex" is the stand-in. Replace it **whole-word only** (regex `\bAlex\b`), or "Alexa" in old comments turns into "Yournamea".
- **Reaction pack is a separate PRIVATE repo** (needs an invite). Without it she still works (stands still, Kenney sounds); run `Get reaction pack.bat` once you're invited.
- **No NVIDIA graphics card?** The listener now detects that and uses the CPU model (`small.en`) by itself. To force it: `set "JARVIS_SPEECH_MODEL=small.en"` in `Start Jarvis.bat`.
- **Claude listener:** in the desktop app's Code tab, Claude loads the Monitor tool with ToolSearch (`select:Monitor`). If your app doesn't have Monitor, run the `claude` terminal app in this folder instead and tell it to keep `helpers/claude_listen.sh` running (put that rule in a `CLAUDE.md`).
- **Fresh installs** (winget Git/Node/Claude): open a NEW terminal or restart before they're on the PATH.
- **Jarvis Doctor:** turn off parts you don't use with the switches at the top (`$UseDiscord`, `$UseLaptopBridge`, `$UseTailscale`, `$UsePad`).
- **Jarvis Pad:** the PDF folder (`ROOT`) is set in `pad_server.py`, `pad_goto.py` and `pad_relink.py`; change all three to your course folder.
- **Discord:** Developer Portal → Bot → turn ON **Message Content Intent**. Put your channel id in `helpers/discord_bridge.py` (`COACH_CHANNEL`). If "Public Bot" won't stay off, set Installation → Install Link to "None" first.
- **Keys:** put `OPENROUTER_API_KEY=...` in a `.env` next to the scripts that need it (never commit it; it's git-ignored).
- **PowerShell 5.1** reads UTF-8 files wrong unless they have a BOM; the `.ps1` files here are saved with one.
