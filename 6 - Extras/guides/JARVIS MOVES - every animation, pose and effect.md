# 🤖 Jarvis moves: every animation, pose and effect

Made 11/30/2026 because I (Claude) told Alex on 11/29 "Jarvis can't do a flip / chicken dance / heart sign", and all three already existed. **Check this list before saying a move doesn't exist.**

Jarvis server: `http://127.0.0.1:8100` · project: `D:\Projects\jarvis-avatar\helpers`

---

## ⭐ Summon list: full shows with lights + sound (use these first)

These are the higher-quality "quiz reaction" combos: an animation **plus** stage lights, a pop-up effect, a face and a sound. All are calls to `http://127.0.0.1:8100`.

| Say this | Call(s) | What happens |
|---|---|---|
| 🐔 "Chicken dance" | `POST /react {"emote":"Chicken Dance","expression":"happy","fx":"confetti","light":"party","ms":6000}` **then** `POST /play_sfx {"audio_path":"sfx/dance/chicken_dance.mp3"}` | Real chicken dance, confetti, party lights, the synced song clip |
| 🎉 "Celebrate" / big win | `POST /react {"mood":"big_fire"}` | Random pick: Cheering, Bling-Bang-Bang-Born, Spin, Backflip, Hip Hop Dance, Chicken Dance or Extreme Thumbs Up, plus confetti, party lights and a hype sound (Chicken Dance brings its own song) |
| 🔥 "Nice one" / small win | `POST /react {"mood":"fire"}` | Fist Pump, Peace_sign, Clapping, Excited…, plus sparkle/fire, gold lights and a cheer sound |
| 😢 "I got it wrong" | `POST /react {"mood":"struggle"}` | Crying, Disappointed, Sad Idle or Shake Head No, plus sweat/gloom, blue lights and a sad meme sound |
| 😌 "Comeback" | `POST /react {"mood":"recovered"}` | Relieved, Nod Yes, Greeting or Waving, plus relief/hearts, pink lights and a giggle |
| ✅ "Done studying" | `POST /react {"mood":"done"}` | Clapping or Cheering, plus confetti, party lights and a done sound |
| 😴 "Break time" | `POST /react {"mood":"break"}` | Yawn, zzz, sleepy lights |
| 🤸 "Do a flip" | `POST /react {"emote":"Backflip","expression":"happy","fx":"sparkle","light":"gold"}` | Backflip (or Front Flip / Running Forward Flip) |
| 💃 "Dance" | `POST /react {"emote":"Hip Hop Dance","fx":"confetti","light":"party","ms":6000}` | Also try Bling-Bang-Bang-Born, Spin or shikanoko |
| 🫶 "Heart sign" | `POST /react {"fx":"pose:heart_hands:6","expression":"happy","light":"pink"}` | Hand-built heart, held 6 s |
| 👍 "Thumbs up" | `POST /react {"fx":"pose:thumbs_up","expression":"happy"}` · huge win: `{"emote":"Extreme Thumbs Up","fx":"confetti","light":"party"}` | |

Notes:
- `{"mood": …}` calls are skipped while she's talking and can be turned off by the "anki_reactions" setting. `{"emote": …}` calls always play.
- Only `{"mood": …}` picks add a move's own soundtrack automatically. For an emote call, send the `/play_sfx` yourself.
- Sound volume is kept soft (0.3) for the housemates.

---

## 1. How to trigger a move

| What | Call | Notes |
|---|---|---|
| Talk + move | `POST :8100/say {"text": "<emote:Backflip><expr:happy> Watch this!"}` | One `<emote:…>` and `<expr:…>` per sentence. The emote name is matched loosely against the **file names** below. |
| Move, no talking | `POST :8100/react {"emote": "Backflip", "expression": "happy"}` | Plays once. You can add `"fx"` and `"light"` (sections 4–5). |
| Hand-built pose | `POST :8100/react {"fx": "pose:heart_hands", "expression": "happy"}` | Add `:8` to hold it for 8 s: `"pose:heart_hands:8"`. |
| Mood combo | `POST :8100/react {"mood": "big_fire"}` | Picks a random move from the mood, plus a sound, a face, fx and lights (section 6). Skipped while she's talking. |
| Stop "thinking" | `POST :8100/thinking_off` | Use when you won't /say anything. |

Quick test from a shell:
```bash
python -c "import json,urllib.request;urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8100/react',data=json.dumps({'emote':'Backflip','expression':'happy'}).encode(),headers={'Content-Type':'application/json'}))"
```

---

## 2. Full-body animations (play with `<emote:NAME>` or `{"emote": "NAME"}`)

Files live in `client/animations/`. Only the **top level** of these 3 folders is scanned (`server/config.py` → `ANIMATION_SOURCES`): `vrma/` is searched first, then `vrma_xr/`, then `mixamo/`. Subfolders (`Gestures Pack Basic/`, `female_locomotion_pack/`) are **not** used.

### 🎉 Big / fun
| Name | Folder |
|---|---|
| **Backflip** | mixamo |
| **Front Flip** | mixamo |
| **Running Forward Flip** | mixamo |
| **Chicken Dance** | mixamo |
| **Hip Hop Dance** | mixamo |
| **Bling-Bang-Bang-Born** (dance) | vrma |
| **Spin** | vrma |
| **shikanoko** (dance) | vrma |
| **goldshi** | vrma_xr |
| Cheering · Excited · Fist Pump · Clapping | mixamo |
| **Extreme Thumbs Up** (crouch, proud-parent thumbs up: huge wins only) | mixamo |
| Golf Chip · Flying Kick · Cross Punch · Punch Combo · Shoot | mixamo / vrma |

### 🙂 Gestures and reactions
| Name | Folder |
|---|---|
| Waving · Greeting · 004_hello_1 | mixamo / vrma |
| Nod Yes · Hard Head Nod · Thoughtful Head Nod | mixamo |
| Shake Head No | mixamo |
| **Peace_sign** | vrma |
| Thinking · Look Around · lookleft · lookright | mixamo / vrma_xr |
| Surprised · woah | mixamo / vrma_xr |
| Bashful · Kiss · kiss_kit · kiss_kitsune | mixamo / vrma |
| Relieved · Happy · Happy Idle · Talking | mixamo |
| Angry · Disappointed · Crying · Sad Idle · Loser | mixamo |
| Yawn · Stretch | mixamo |
| Fan Face Idle · Check Nails Idle | mixamo |
| headpat1 · headpat_cover · headpat_swat · stop_it · touch_ears | vrma / vrma_xr |
| 005_smartphone · 006_drinkwater · 002_dogeza (bow) · 003_humidai · 007_gekirei · 008_gatan | vrma |
| Model_pose · 001_motion_pose · show_full_body | vrma |

### 🚶 Body / locomotion
Walking · Walking_inplace · walking_modiff · Catwalk Walk · Sneak Walk · Goofy Running · Squat · Bicycle Crunch · Sitting · Sitting_idle · Laying Sleeping · Female Laying Pose · Female Standing Pose · Idle · idle_calm · Standing Idle

**Adding one:** drop an `.fbx` (Mixamo, *without skin*, FBX Binary) or `.vrma` into `mixamo/` or `vrma/` (not a subfolder). Name the file after what it looks like, then tell her "/reload" or restart. Details: `client/animations/README.txt`.

---

## 3. Hand-built poses (exact hand shapes) → `{"fx": "pose:NAME"}`

Engine and list: `client/animation/poseOverlay.js` (`POSES`). How-to and tested numbers: `client/HOW TO animate Jarvis (poses).md`.

| Pose | What it does |
|---|---|
| `thumbs_up` | 👍 with a little pump |
| `heart_hands` | 🫶 big open heart (v9, matched to Alex's photo) |
| `point` | points |
| `scratch_head` | 🤔 hand up, scratching her head |
| `air_quotes` | both hands, two-finger curls |
| `count_1` … `count_5` | holds up 1–5 fingers |
| `count_to_3` / `count_to_5` | counts up, ~0.9 s per finger |
| `count_sync` | arms counting that follows her voice: say lines starting "One, …", "Two, …" (each line 40+ characters) |

---

## 4. Faces (`<expr:…>` or `"expression"`)
happy · sad · angry · relaxed · surprised · neutral (similar words get mapped: "sleepy" and "yawn" have their own looks in some moods).

## 5. Effects (`"fx"`) and stage lights (`"light"`)
- **fx:** sparkle · fire · confetti · sweat · gloom · relief · hearts · zzz · `pose:<name>`
- **light presets** (`client/overlay/stageLights.js`): gold · party · blue · pink · sleepy

## 6. Mood combos (`{"mood": …}`)
| Mood | Moves it picks from | Face · fx · light |
|---|---|---|
| `fire` | Fist Pump, Peace_sign, Clapping, Excited, Happy, Golf Chip, Happy Idle | happy · sparkle/fire · gold |
| `big_fire` | Cheering, Bling-Bang-Bang-Born, Spin, **Backflip**, Hip Hop Dance, **Chicken Dance**, Extreme Thumbs Up | happy · confetti · party |
| `struggle` | Crying, Disappointed, Sad Idle, Shake Head No | sad · sweat/gloom · blue |
| `recovered` | Relieved, Nod Yes, Greeting, Waving, Hard Head Nod, Happy Idle | relaxed · relief/hearts · pink |
| `break` / `break_nudge` | Yawn | yawn · zzz · sleepy |
| `done` | Clapping, Cheering | happy · confetti · party |

---

## Requests → what to call
- "Do a flip" → `{"emote": "Backflip"}` (or Front Flip / Running Forward Flip)
- "Chicken dance" → `/react {"emote": "Chicken Dance", "fx": "confetti", "light": "party"}` **plus** `POST :8100/play_sfx {"audio_path": "sfx/dance/chicken_dance.mp3"}`. The emote-only /react does NOT play a move's soundtrack; only `{"mood": …}` picks do. Synced soundtracks are listed in `client/sfx/dance/anim_sounds.json` (the chicken dance clip is the song from 7.75 s, 4.8 s long, synced in `client/sync_tool.html`).
- "Heart sign" → `{"fx": "pose:heart_hands:6", "expression": "happy"}`
- "Thumbs up" → `{"fx": "pose:thumbs_up"}` · huge win → `{"emote": "Extreme Thumbs Up"}`
- "Dance" → Hip Hop Dance / Bling-Bang-Bang-Born / shikanoko / Spin
- "Wave / say hi" → Waving or Greeting · "Bow" → 002_dogeza
