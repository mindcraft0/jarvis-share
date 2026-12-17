# ✍️ Drawing tablet for the Jarvis Pad (what Alex uses on his PC)

No iPad? A cheap **pen tablet** makes the Jarvis Pad feel like writing on paper, right on the PC.

## What we bought
**HUION Inspiron H640P** pen tablet: small, cheap (about $30–40), with a battery-free pen that has **2 side buttons**. Any Huion/Wacom-style tablet with programmable pen buttons works the same way.

## Setup (about 10 minutes)
1. Install the **Huion driver** from huion.com (Support → Drivers), and plug in the tablet.
2. In the Huion app, under **Work Area**, map the tablet to **one monitor** (the one you study on). Tip: a "Switch Screen" hotkey like Ctrl+Alt+M lets you move it between monitors.
3. Under the **Digital Pen** tab, set the two pen buttons to **keyboard keys** (keys arrive instantly; right-click lags through Windows Ink):

| Pen button | Set it to | What it does in Jarvis Pad |
|---|---|---|
| **Upper button** | Keyboard **F9** | 🔁 **Next tool:** cycles marker → 🟨 highlighter → 🩹 tape → 🧽 eraser → ✋ move, without reaching for the toolbar |
| **Lower button** | Keyboard **F8** | 👆 **"Finger" / scroll mode:** the pen now drags and scrolls the page like a finger. Taps still open stickies and peek under tape. Press again to go back to writing. **Double-tap it** = ↶ undo. |

4. Open the Jarvis Pad in Chrome and try it. A small ring follows the pen tip, because Windows hides the cursor while drawing.

## Good to know
- The pad already handles pen quirks: it ignores the fake touch events Chrome sends for pens, smooths tape lines, and snaps nearly-straight tape straight.
- Hover-only button presses don't reach the browser, which is why scroll mode is a **toggle**, not hold-to-scroll.
- The Huion app runs as admin, so the AI can't click inside it. Set the buttons yourself (it's 2 minutes).
- Want different buttons? In `pad.html`, search `F8` (scroll toggle) and `PEN_CYCLE` (the tool order) and change them.
