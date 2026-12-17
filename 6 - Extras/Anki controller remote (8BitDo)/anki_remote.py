"""8BitDo Zero 2 -> Anki desktop keys.

The Zero 2 connects to Windows as an Xbox (XInput) controller, and Anki desktop ignores
controllers. This reads the controller and presses keyboard keys, only while an Anki window
is in front. No installs needed (uses Windows' built-in XInput + SendInput).

Run:   python anki_remote.py          (normal)
       python anki_remote.py --test   (prints which button you pressed, sends nothing)

Mapping follows mentor Kashyap's slide 9, using the LETTERS PRINTED on the remote:
  A = More Time! (P)     B = Again     X = flip, then Good (Space)     Y = Red flag (Ctrl+1)
  L = Bury     R = Undo      Start = Suspend
  Select = talk to Jarvis: press, speak, press again to send (works even when Anki isn't in front)
  When Alexa asks "take a break?": X = yes, B = no (only during the question; A stays Anki's)
  D-pad up/down = scroll the card (hold to keep scrolling)
  D-pad right/left = zoom in/out (F13-F16, handled by the Ask Jarvis add-on)
Picture of this mapping: button_map.png (edit button_map.svg and re-render if MAPPING changes).
"""
import ctypes
import json
import urllib.request
import sys
import time
from ctypes import wintypes

# --- XInput -----------------------------------------------------------------------------
class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [("wButtons", wintypes.WORD), ("bLeftTrigger", ctypes.c_ubyte),
                ("bRightTrigger", ctypes.c_ubyte), ("sThumbLX", ctypes.c_short),
                ("sThumbLY", ctypes.c_short), ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [("dwPacketNumber", wintypes.DWORD), ("Gamepad", XINPUT_GAMEPAD)]


for _dll in ("XInput1_4", "XInput1_3", "XInput9_1_0"):
    try:
        xinput = ctypes.windll.LoadLibrary(_dll)
        break
    except OSError:
        continue
else:
    sys.exit("XInput not found on this PC.")

# XInput bit -> label printed on the 8BitDo. 8BitDo's Xbox mode is positional:
# printed A (right) = Xbox B, printed B (bottom) = Xbox A, printed X (top) = Xbox Y, printed Y (left) = Xbox X.
BITS = {
    0x0001: "Dpad up", 0x0002: "Dpad down", 0x0004: "Dpad left", 0x0008: "Dpad right",
    0x0010: "Start", 0x0020: "Select", 0x0100: "L", 0x0200: "R",
    0x2000: "A", 0x1000: "B", 0x8000: "X", 0x4000: "Y",
}

# --- keys ---------------------------------------------------------------------------------
VK = {"1": 0x31, "3": 0x33, "space": 0x20, "j": 0x4A, "-": 0xBD, "z": 0x5A, "2": 0x32,
      "y": 0x59, "r": 0x52, "p": 0x50, "up": 0x26, "down": 0x28, "F13": 0x7C, "F14": 0x7D, "F15": 0x7E, "F16": 0x7F, "ctrl": 0x11, "shift": 0x10}

MAPPING = {
    "A": ["p"],               # More Time! (Speed Focus Mode add-on)
    "B": ["1"],               # Again
    "X": ["space"],           # show answer (on the answer side, Space = Good too)
    "Y": ["ctrl", "1"],       # Red flag on/off (review flagged cards with Claude after the session)
    "L": ["-"],               # Bury card
    "R": ["ctrl", "z"],       # Undo
    "Start": ["shift", "2"],  # @ = Suspend card
    "Select": "PTT",          # push-to-talk to Jarvis (see touch_ptt)
    # D-pad keys are handled by the Ask Jarvis add-on (scrolls/zooms the card itself, focus doesn't matter)
    "Dpad up": ["F13"],           # scroll up a bit
    "Dpad down": ["F14"],         # scroll down a bit
    "Dpad right": ["F15"],        # zoom in
    "Dpad left": ["F16"],         # zoom out
}
# Held buttons that keep firing (like holding an arrow key): first repeat after REPEAT_DELAY, then every REPEAT_EVERY.
REPEAT = {"Dpad up", "Dpad down"}
REPEAT_DELAY, REPEAT_EVERY = 0.30, 0.06

user32 = ctypes.windll.user32
KEYUP = 0x0002


EXTENDED = {0x26, 0x28}  # arrow keys need the extended-key flag or they can act like numpad 8/2
MAPVK_VK_TO_VSC = 0


def press(keys):
    codes = [VK[k] for k in keys]
    for c in codes:
        ext = 0x0001 if c in EXTENDED else 0
        user32.keybd_event(c, user32.MapVirtualKeyW(c, MAPVK_VK_TO_VSC), ext, 0)
    for c in reversed(codes):
        ext = 0x0001 if c in EXTENDED else 0
        user32.keybd_event(c, user32.MapVirtualKeyW(c, MAPVK_VK_TO_VSC), ext | KEYUP, 0)


PTT_FILE = r"D:\Projects\jarvis-avatar\helpers\claude_ptt"


STATE_FILE = r"D:\Projects\jarvis-avatar\helpers\anki_state.txt"


def cancel_open_turn():
    """B while Jarvis/Alexa is listening (an accidental Select, or a garbled transcript) = Esc on her page:
    throw the turn away, send nothing, and don't press Again in Anki. Only during an open turn; otherwise B = Again."""
    try:
        req = urllib.request.urlopen("http://127.0.0.1:8100/voice_state", timeout=0.3)
        state = json.loads(req.read()).get("state")
    except Exception:
        return False
    if state not in ("wake", "armed", "listening", "countdown"):
        return False
    try:
        import pathlib
        pathlib.Path(PTT_FILE).with_name("voice_cancel").touch()   # same file POST /voice_cancel touches
    except OSError:
        return False
    return True


def on_overview():
    """True only on a deck's overview screen (e.g. Custom Study "finished for now"), as reported by the
    Ask Jarvis add-on. Anything else (a card, the deck list, file missing) = False, so X stays Space."""
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return f.read().strip() == "overview"
    except OSError:
        return False


def touch_ptt():
    """Alexa's talk loop watches this file: 1st press = start listening for Jarvis, next press = send.

    On the laptop (no Alexa here), Select opens Type to Jarvis instead.
    """
    import os
    if not os.path.isdir(os.path.dirname(PTT_FILE)):
        if anki_in_front():
            press(["shift", "j"])
        return
    with open(PTT_FILE, "a"):
        pass
    os.utime(PTT_FILE, None)


BREAK_FILE = r"D:\Projects\jarvis-avatar\helpers\break_state.json"


def break_answer(name):
    """Only while Alexa asks "take a break?": X = yes / B = no (his usual yes/no buttons) instead of
    flip / Again. During the break itself nothing is intercepted, so A still pauses Anki's
    auto-again. Returns True if the press was used for the answer (so Anki doesn't get it)."""
    import json
    import os
    import urllib.request
    if name not in ("X", "B") or not os.path.exists(BREAK_FILE):
        return False
    try:
        with open(BREAK_FILE, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return False
    if st.get("state") != "asking" or time.time() > st.get("until", 0):
        return False
    import threading

    def send():   # in the background: never hold up the remote, and never let A/B leak into Anki
        try:
            req = urllib.request.Request("http://127.0.0.1:8100/break_answer",
                                         data=json.dumps({"answer": "yes" if name == "X" else "no"}).encode(),
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
        except Exception as e:
            log(f"break answer failed: {e}")
    threading.Thread(target=send, daemon=True).start()
    return True


def anki_in_front():
    hwnd = user32.GetForegroundWindow()
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    title = buf.value
    # Anki's main window title ends in "- Anki"; check the process name to be sure.
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid.value)
    exe = ""
    if h:
        size = wintypes.DWORD(260)
        b = ctypes.create_unicode_buffer(260)
        if ctypes.windll.kernel32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(size)):
            exe = b.value.lower()
        ctypes.windll.kernel32.CloseHandle(h)
    return exe.endswith("anki.exe") or title.endswith("- Anki")


def focus_anki():
    """Bring Anki's main window to the front (X pressed while another app has focus)."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.endswith("- Anki"):
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(each, 0)
    if not found:
        return False
    hwnd = found[0]
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)                 # SW_RESTORE
    user32.keybd_event(0x12, 0, 0, 0)              # a tap of Alt lets a background app take focus
    user32.keybd_event(0x12, 0, KEYUP, 0)
    user32.SetForegroundWindow(hwnd)
    return True


STICK_DEADZONE = 16000
LOG_FILE = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "anki_remote.log")


def log(msg):
    """Last presses, so Claude can see what the remote actually sent."""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except OSError:
        pass


# --- Switch mode (Y + power, shows up as "Pro Controller") -------------------------------------
# Added 2026-10-20 so ONE remote mode works on both the PC and the iPad (Jarvis Pad). Windows doesn't expose a
# Switch controller through XInput, so read it with SDL (pygame) and turn it into the same XInput bit pattern.
import os as _os
_os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")   # keep reading while Anki (not us) is in front
_os.environ.setdefault("SDL_GAMECONTROLLER_USE_BUTTON_LABELS", "1")   # A means the button PRINTED A
_sw = {"ok": None, "ctl": None, "next": 0.0}


def switch_buttons():
    """XInput-style bitmask from a Switch-mode remote, or None if there isn't one."""
    try:
        if _sw["ok"] is None:
            import pygame
            import pygame._sdl2.controller as ctl
            pygame.display.init()        # SDL needs the video subsystem for events (no window is opened)
            pygame.joystick.init()
            ctl.init()
            _sw.update(ok=True, pg=pygame, mod=ctl)
        if not _sw["ok"]:
            return None
        pg, ctl = _sw["pg"], _sw["mod"]
        pg.event.pump()
        c = _sw["ctl"]
        if c is None or not c.attached():
            _sw["ctl"] = None
            if time.time() < _sw["next"]:
                return None
            _sw["next"] = time.time() + 1.0
            for i in range(pg.joystick.get_count()):
                if ctl.is_controller(i):
                    _sw["ctl"] = c = ctl.Controller(i)
                    break
            if c is None:
                return None
        g = c.get_button
        bits = 0
        for btn, bit in ((pg.CONTROLLER_BUTTON_A, 0x2000), (pg.CONTROLLER_BUTTON_B, 0x1000), (pg.CONTROLLER_BUTTON_X, 0x8000),
                         (pg.CONTROLLER_BUTTON_Y, 0x4000), (pg.CONTROLLER_BUTTON_BACK, 0x0020), (pg.CONTROLLER_BUTTON_START, 0x0010),
                         (pg.CONTROLLER_BUTTON_LEFTSHOULDER, 0x0100), (pg.CONTROLLER_BUTTON_RIGHTSHOULDER, 0x0200),
                         (pg.CONTROLLER_BUTTON_DPAD_UP, 0x0001), (pg.CONTROLLER_BUTTON_DPAD_DOWN, 0x0002),
                         (pg.CONTROLLER_BUTTON_DPAD_LEFT, 0x0004), (pg.CONTROLLER_BUTTON_DPAD_RIGHT, 0x0008)):
            if g(btn):
                bits |= bit
        # 2026-11-01: on the PC in this mode ("Bluetooth Wireless Controller", 15 buttons / 4 axes / 1 hat) the D-pad is a HAT that
        # SDL's controller mapping doesn't pass on -> read the raw hat too
        try:
            if _sw.get("joy") is None or _sw.get("joy_for") is not c:
                _sw["joy"] = next((pg.joystick.Joystick(i) for i in range(pg.joystick.get_count()) if pg.joystick.Joystick(i).get_numhats()), None); _sw["joy_for"] = c
            j = _sw["joy"]
            if j is not None:
                hx, hy = j.get_hat(0)
                if hy > 0: bits |= 0x0001
                if hy < 0: bits |= 0x0002
                if hx < 0: bits |= 0x0004
                if hx > 0: bits |= 0x0008
        except Exception:
            _sw["joy"] = None
        # the Zero 2 also sends its D-pad as the right stick in this mode (seen on the iPad): accept both sticks
        for ax, ay in ((pg.CONTROLLER_AXIS_RIGHTX, pg.CONTROLLER_AXIS_RIGHTY), (pg.CONTROLLER_AXIS_LEFTX, pg.CONTROLLER_AXIS_LEFTY)):
            x, y = c.get_axis(ax), c.get_axis(ay)        # SDL: -32768..32767, +y = down
            if y < -STICK_DEADZONE: bits |= 0x0001
            if y > STICK_DEADZONE: bits |= 0x0002
            if x < -STICK_DEADZONE: bits |= 0x0004
            if x > STICK_DEADZONE: bits |= 0x0008
        return bits
    except Exception as e:
        if _sw["ok"] is None:
            print(f"(Switch-mode support off: {e})")
        _sw["ok"] = False
        return None


def main():
    test = "--test" in sys.argv
    print("Anki remote running." + (" TEST MODE: press buttons, nothing is sent." if test else
          " Keys only go to Anki. Ctrl+C to stop."))
    state = XINPUT_STATE()
    prev = 0
    held_since = {}
    last_fire = {}
    connected = None
    while True:
        ok = None
        for pad in range(4):
            if xinput.XInputGetState(pad, ctypes.byref(state)) == 0:
                ok = pad
                break
        sw = switch_buttons() if ok is None else None          # Switch mode (Pro Controller) when there's no XInput pad
        if (ok is not None or sw is not None) != connected:
            connected = ok is not None or sw is not None
            print(("🎮 Remote connected." + (" (Switch mode)" if sw is not None else "")) if connected else "… Waiting for the remote (turn it on).")
        buttons = state.Gamepad.wButtons if ok is not None else (sw or 0)
        if ok is not None:   # the Zero 2 in Xbox mode sends its D-pad as the RIGHT stick (left stick too, just in case)
            g = state.Gamepad
            for sx, sy in ((g.sThumbRX, g.sThumbRY), (g.sThumbLX, g.sThumbLY)):
                if sy > STICK_DEADZONE: buttons |= 0x0001
                if sy < -STICK_DEADZONE: buttons |= 0x0002
                if sx < -STICK_DEADZONE: buttons |= 0x0004
                if sx > STICK_DEADZONE: buttons |= 0x0008
        pressed = buttons & ~prev
        prev = buttons
        now = time.time()
        for bit, name in BITS.items():
            if name in REPEAT and buttons & bit and not pressed & bit and not test:
                if now - held_since.get(name, now) >= REPEAT_DELAY and now - last_fire.get(name, 0) >= REPEAT_EVERY:
                    if anki_in_front():
                        press(MAPPING[name])
                    last_fire[name] = now
            if pressed & bit:
                held_since[name] = now
                last_fire[name] = now
                keys = MAPPING.get(name)
                if test:
                    print(f"pressed {name:9s} -> {('+'.join(keys) if isinstance(keys, list) else keys) if keys else '(unused)'}")
                elif name == "B" and cancel_open_turn():
                    log("B -> cancelled the listening turn (like Esc), nothing sent to Anki")
                elif break_answer(name):
                    log(f"{name} -> break {'yes' if name == 'X' else 'no'} (not sent to Anki)")
                elif keys == "PTT":
                    touch_ptt()
                    log(f"{name} -> push-to-talk")
                elif name == "X" and not anki_in_front():
                    ok = focus_anki()             # first X just brings Anki back to the front
                    log("X -> focused Anki" if ok else "X -> Anki window not found")
                elif name == "X" and on_overview():
                    press(["r"])          # "Congratulations, finished for now" in Custom Study: Rebuild...
                    time.sleep(0.8)
                    press(["space"])      # ...then Study Now
                    log("X -> r (rebuild) + space (study now): on the overview screen")
                elif keys:
                    front = anki_in_front()
                    if front:
                        press(keys)
                    log(f"{name} -> {'+'.join(keys)}" + ("" if front else "  (skipped: Anki not in front)"))
        time.sleep(0.015 if connected else 0.25)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
