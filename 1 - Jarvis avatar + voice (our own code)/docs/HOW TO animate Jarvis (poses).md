# 🤖 How to animate Jarvis (hand-built poses)

Made 11/9 after Alex asked: "make Jarvis give a thumbs up with your new powers, and make a note of how to animate Jarvis."

## Two ways Jarvis moves

| | Mixamo moves (the old way) | Hand-built poses (new, 11/9) |
|---|---|---|
| What it is | `.fbx` files in `client/animations/mixamo/` (Waving, Nod Yes, Clapping…) | A few joint angles written in code |
| Trigger | `/say` with `<emote:Nod Yes>`, or `POST /react {"emote": "..."}` | `POST /react {"fx": "pose:thumbs_up", "expression": "happy"}` |
| Good for | Big full-body moves someone already animated | Exact hand shapes and gestures nobody made an FBX for (👍, ✌️, pointing, counting fingers) |

## How hand-built poses work (same idea as the OPP Motion Lab)

1. **A pose is anatomy, not bone math.** You write the angles like a PT would, per side (`L` / `R`) plus the center (`C`):
   - Shoulder: `sf` flexion, `sa` abduction, `sh` horizontal adduction, `sr` long-axis spin
   - Elbow and forearm: `ef` elbow flexion, `fp` forearm roll (0 = thumb up, + = pronate)
   - Wrist: `wf` flexion, `wd` radial/ulnar
   - Fingers: `mcp` / `pip` / `dip` curl, `fsp` spread
   - Thumb: `tha` abduction, `thf` flexion (negative = sticks out), `thr` roll
   - Center: `nf ns nr` neck flexion / sidebend / rotation, `tf ts tr` trunk flexion / sidebend / rotation
2. **`poseOverlay.js` turns those into bone rotations.** It uses the same `setArm` / `setFingers` math as `motion_lab.html`: the T-pose arm is dropped 74° to hang, then flexion, abduction and spin are applied as quaternions. The right side is a mirror of the left.
3. **It's an overlay.** Every frame, after the Mixamo idle has posed her, the pose's bones are slerped toward the target. The weight ramps 0 → 1, holds, then goes back to 0. So she keeps breathing and talking, and control returns smoothly.
4. **Keyframes.** A pose has `frames: [{t, R, L, C}]`. `t` = seconds from the start, and she blends between frames. The thumbs up has three frames, which make the little pump.

## Make a new pose

1. Add it to `POSES` in `client/animation/poseOverlay.js`, for example:
   ```js
   peace: { expression: 'happy', hold: 1.5, frames: [
     { t: 0.45, R: { sf: 35, sa: 20, sh: 10, ef: 95, fp: 0, fsp: 15, tha: 40, thf: 60 } } ] },
   ```
   For ✌️, curl the ring and little fingers separately; that needs per-finger keys, a TODO if wanted.
2. Test it live without saving: open http://127.0.0.1:5173 in a browser tab, then in the console:
   ```js
   window.jarvisMuted = true;   // so the test tab doesn't talk over the real one
   window.jarvisPose({ R: { sf: 35, sa: 20, sh: 10, ef: 95, fp: 0, mcp: 90, pip: 100, dip: 70, tha: 15, thf: -25 } }, { hold: 30 })
   ```
   Then tweak the numbers and call it again. Screenshot it before telling Alex (see "test UI before handoff").
3. Fire it on the real Jarvis: `POST :8100/react {"fx": "pose:<name>", "expression": "happy"}`.
   The browser page needs a refresh after editing `poseOverlay.js` or `app.js`.

## Tested numbers

- 👍 **thumbs_up** (11/9): `R: sf 35, sa 20, sh 10, ef 95, fp 0, mcp 90, pip 100, dip 70, tha 15, thf -25`, plus a pump to sf 42 / ef 85.
  - First try (`sh 25`, `ef 100`) put the fist at her collar.
  - `sh 0`, `sa 25` was clear but too far out to the side.
  - `sh 10` is the sweet spot.

## Files

- `client/animation/poseOverlay.js`: the engine, plus `POSES`.
- `client/app.js`: three small hooks, each marked 👍:
  1. Install after the outfit loads.
  2. `window.__poseOverlay` runs in the render loop after `animationMgr.update`.
  3. Message handler: `{type:'pose', name}` or fx `pose:<name>`.
  - Backup before the change: `app.js.bak-pose`.
- Source of the math: `client/motion_lab.html` (`setArm`, `setFingers`, `setCenter`).

## ✋ Per-finger curl, counting and air quotes (added 11/9)

- **Per-finger curl:** `cI cM cR cL` (index, middle, ring, little), 0 = straight, 1 = fist. These override `mcp`/`pip`/`dip` for that finger.
  - Palm toward the viewer = `fp: -80`. Thumb tucked = `tha 30, thf 60`.
- **Presets:**
  - `count_1` … `count_5`
  - `count_to_3` / `count_to_5`: about 0.9 s per finger, not tied to speech
  - `air_quotes`: both hands, two finger curls

### 🔢 Counting in sync with her voice
1. Fire `POST /react {"fx": "pose:count_sync"}`. That arms it for 25 s, and each match re-arms it.
2. Then `/say`: any speech clip that **starts with** one / two / three / four / five, first…fifth, or 1-5 raises that many fingers as the clip starts. It morphs from the last hand shape, with no drop to idle.

**GOTCHAS:**
- `/say` merges sentences into clips of **at least 40 characters**, so each numbered line must be 40+ characters long, or it gets glued onto the next one.
- Don't start the intro with a number word: "Three things raise…" fires three fingers.
- Good: "Let me count the things that raise resistance for you. One, a thicker blood, so higher viscosity. Two, …"

Code: `jarvisCountCue(audio_text)` is called inside the playback queue right after `playAudioUrl` (when the clip is HEARD; same spot as clipSignal and the subtitles). The first version cued on message arrival and ran ahead of her voice, because clips queue. Backups: `poseOverlay.js.bak-count`, `.bak-sync`, and `app.js.bak-countsync`.

## 🤔 scratch_head + 🫶 heart_hands (11/9)

- **scratch_head**: `R: sf 30, sa 112, sh 10, sr -60, ef 132, fp 30, wf 30`, with the fingers wiggling 6 times and the head tilting toward the hand.
  - **Lesson:** to get a hand UP beside the head, spin the humerus (`sr -60`). More abduction alone (`sa 135`) drops the hand to the shoulder.
- **heart_hands**: both hands use `sf 28, sa 28, sh 27, ef 108, fp -85, wd 20, wf -25, mcp 30, pip 80, dip 60, tha 30, thf -10`, with the trunk locked forward.
  - `sh 27` = the fingertips touch; `sh 29` = the hands overlap.
- **Testing tip:** the default 800px browser pane is too small to see fingers. Use `resize_window` at 1600x1600, then zoom on the hands at about (320,150)-(480,310). Reset to the desktop size afterwards.
- **heart_hands v2** (Alex said v1 "needs to be much better"): `sf 28, sa 22, sh 25, ef 100, fp -85, wd 24, wf -25, mcp 50, pip 55, dip 35, fsp -8, tha 30, thf -15`.
  - Center: `C: {tf 0, ts 0, tr 0, hips 0}`. **`hips: 0` locks the pelvis forward** (new key): her idle sway was turning her sideways, which made the hands overlap.
  - Lessons:
    - v1 sat at her chin.
    - Even mcp/pip curl = smooth rounded tops; a big pip with a small mcp looks like claws.
    - `fp +80` (palms to her) points the thumbs outward, which is wrong for this rig.
- **heart_hands v3** (Alex: "palms should be facing each other, like a sideways thing"): `fp -40` (not -85), `wd 30, wf -10, sh 28, tha 40, thf -25`; the rest as in v2. This gives two C-shaped halves with the palms angled toward each other, and it matches his reference photo.
  - **Tip:** test several variants in ONE browser_batch (pose → zoom, ×3), then compare side by side.
- **heart_hands v4 (final, 11/9)**: `sh 30, tha 70, thf -15, lockSh: 1`; the rest as in v3. Alex's thumb chart: the heart uses palmar **abduction** (thumb perpendicular to the palm), and with the palms facing each other that points the thumbs at each other.
  - **New key `lockSh: 1`**: puts the clavicles at rest. Without it the idle's shoulder bob moved the hands, and the SAME numbers gave a different heart each run, which made tuning impossible.
  - Rig note: `tha` = palmar abduction, `thf` negative = thumb extension (radial, in the palm plane).
- **heart_hands v5 (FINAL, 11/9)**: `fp -10` (palms squarely facing each other), `tha 80` (both thumbs abducted), `mcp 45 pip 50 dip 40` (even finger curve), `sh 30`, `lockSh`.
  - ⚠ **Rig quirk found:** thumb abduction `tha` is not mirrored right for the RIGHT hand. To abduct both thumbs the same way, give `R` a **negative** tha (`R: {...H, tha: -H.tha}`). At fp -40 it was hidden; at fp -10 her right thumb pointed straight up.
  - Older right-hand poses (thumbs up, counting) used small tha values and were tuned visually, so they're fine as they are.
- **heart_hands v6**: + radial deviation `wd 50` (Alex). In this rig a positive `wd` = RADIAL. At 65 the fingers overlap.
- **heart_hands v7**: new key `thip` = thumb IP joint by itself (negative = hyperextension). `thip -35` makes the bottom point; `-55` flicks up into a notch, and positive values flatten it. Right-hand `thip` needs no sign flip.
- **heart_hands v8 (11/9)**: the thumb tips now TOUCH instead of crossing: `tha 60` (was 80) plus wrist flexion `wf +10` (was -10); `wf 20` leaves a gap.
  - **Close-up testing:** load `:5173/?lowpower=0&cam=fixed` (turns off the auto camera), scroll-zoom about 20 ticks, and zoom the screenshot on the hands. That's the only way to tell "crossing" from "touching".
- **heart_hands v9 (11/9, matched to the sunset photo)**: a BIG open heart: `sh 26, wf 0, mcp 30 pip 35 dip 25` (long, gently curved fingers), `tha 75 thf -10 thip -15` (near-straight thumbs meeting at the bottom). v8 was too tight and compact to read at normal distance.
- **Hold time from outside:** `{"fx": "pose:heart_hands:8"}` holds the pose for 8 s (app.js splits on `:`).
