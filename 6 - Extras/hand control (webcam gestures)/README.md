# Hand control (2026-11-14)
Control the PC with hand gestures through the Logitech C920 webcam. **Fully local:** MediaPipe (Apache-2.0, open source) runs the `hand_landmarker.task` model on this PC, and frames are never saved or sent anywhere. The script has no network code.

**Run:** `.venv\Scripts\python.exe hand_control.py` (with a preview window; Q quits) or add `--no-preview`.

| Gesture | Action |
|---|---|
| ☝️ index up | move the mouse (hand moves inside the middle box of the picture) |
| 🤏 pinch thumb + index | click (hold the pinch = drag) |
| ✌️ index + middle up | scroll (move the hand up/down) |
| ✋ high five (all 5 up) | "lift your finger off the trackpad": cursor stops, point again to continue |

**Tuning (top of the script):** BOX (hand area mapped to the screen), SMOOTH, PINCH_ON/OFF.
**Ideas next:** 👍/👎 for Anki, swipe = next song, fist = lights, "Jarvis" gesture.
**Known issue:** Windows lets only one app use the webcam at a time. If Discord has it open (e.g. its video settings), the script can't read frames.
