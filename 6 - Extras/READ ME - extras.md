# 6 - Extras

| Folder | What it is |
|---|---|
| **guides/** | Alex's Jarvis docs: **JARVIS MOVES** (every animation, pose and effect, and how to call it), **STUDY PIPELINE** (how a lecture becomes slides, notes, quizzes and games, including the prompts), **TOOLS** (how the AI drives Anki, Chrome and the PC), and the **VRoid outfits plan**. Some lines are Alex-specific; adapt them. |
| **hand control (webcam gestures)/** | Control the mouse with hand gestures over a webcam: MediaPipe, all local, video never leaves the PC. `calibrate.py` first, then `hand_control.py`. There's a tutorial page. |
| **smart lights (Kasa)/** | Kasa smart-bulb control (`python-kasa`, needs Python 3.13): on/off, alarm sunrise, disco, answer flashes (green/red when you get quiz questions right or wrong), and clap-to-toggle. Save **your own** Kasa login with `save_kasa_login.py` (it goes in the Windows keyring, never in a file). |
| **Anki controller remote (8BitDo)/** | Use a small Bluetooth game controller as an Anki remote. The button map pictures are included. Heads-up from experience: on the 8BitDo Zero 2, the D-pad shows up as the **right stick**. |
| **pad kit + games/** | `make_pad_kit.py` (vocab, checks, one-liners, quiz stickies per lecture chunk), `redbox_tape.py` (Label Hunt: hides figure labels for practice), `make_order_up.py` + `Order Up.html` (put-the-steps-in-order game), and the 🌱 **Seed Garden** (`seed_garden.js`: a flower grows as you answer quiz questions) + 🌼 **Garden Walk** (`garden_walk.html`: a handheld-style game where your bloomed flowers get planted and you walk around). |
