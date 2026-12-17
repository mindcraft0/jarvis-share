"""✋ Hand control for Alex's PC (2026-11-14). 100% local: webcam frames -> MediaPipe hand model on THIS computer
-> mouse actions. No network code, nothing saved to disk, frames are dropped right after processing.

  .venv\\Scripts\\python.exe hand_control.py            (with a small preview window; press Q in it to quit)
  .venv\\Scripts\\python.exe hand_control.py --no-preview

Gestures (right or left hand, palm facing the camera):
  ☝️  index finger up            -> move the mouse (fingertip steers; your hand moves inside the middle of the picture)
  🤏 pinch thumb + index         -> mouse button down; let go = release (quick pinch = click, pinch-and-move = drag)
  ✌️  index + middle up          -> scroll: move the hand up/down
  ✋ high five (all 5 fingers up)  -> finger OFF the trackpad: cursor stays put; point again = picks up from there
"""
import sys, os, time, math, json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import cv2, numpy as np, pyautogui
import mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions

pyautogui.FAILSAFE = False; pyautogui.PAUSE = 0
SW, SH = pyautogui.size()
import ctypes as _ct
_ct.windll.user32.SetProcessDPIAware()
_gm = _ct.windll.user32.GetSystemMetrics
VX, VY, VW, VH = _gm(76), _gm(77), _gm(78), _gm(79)   # 🖥️🖥️ the WHOLE desktop (both monitors: 3520x1080 on 11/14)
PREVIEW = "--no-preview" not in sys.argv
BOX = (0.32, 0.45, 0.68, 0.67)   # 11/14 v4: wide + short like the 2-monitor desktop (3520x1080), still small hand moves
SMOOTH = 0.35                         # 0..1, lower = smoother but laggier cursor
PINCH_ON, PINCH_OFF = 0.32, 0.50      # 3D thumb-TIP to index-TIP / hand size. 11/14 v3: stricter, the bottom of a fingertip circle read as a pinch

lm = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
    base_options=BaseOptions(model_asset_path="hand_landmarker.task"),
    running_mode=vision.RunningMode.VIDEO, num_hands=1,
    min_hand_detection_confidence=0.6, min_hand_presence_confidence=0.6, min_tracking_confidence=0.5))

cap = cv2.VideoCapture(0, cv2.CAP_MSMF)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # less USB/decoding delay on the C920
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480); cap.set(cv2.CAP_PROP_FPS, 30)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)                               # always the newest frame, not a queued old one
if not cap.isOpened():
    sys.exit("can't open the webcam (is Discord or another app using it?)")


STATUS = {"hand": False, "mode": "starting", "paused": False, "fingers": [], "pinch": None, "fps": 0}


class _Status(BaseHTTPRequestHandler):   # 127.0.0.1 ONLY: the tutorial page reads live status (text, never video)
    def do_GET(self):
        b = json.dumps(STATUS).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass


threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 8177), _Status).serve_forever, daemon=True).start()


class OneEuro:
    """Adaptive smoothing (One Euro filter): steady when your hand is still (no jitter), almost no lag when it moves fast."""
    def __init__(self, min_cutoff=0.8, beta=0.02, d_cutoff=1.0):   # 0.8 (was 1.2): steadier now that the box is smaller
        self.mc, self.b, self.dc, self.x, self.dx, self.t = min_cutoff, beta, d_cutoff, None, 0.0, None
    @staticmethod
    def _a(cutoff, dt): r = 2 * math.pi * cutoff * dt; return r / (r + 1)
    def __call__(self, x, t):
        if self.x is None: self.x, self.t = x, t; return x
        dt = max(1e-3, t - self.t); self.t = t
        dx = (x - self.x) / dt; self.dx += self._a(self.dc, dt) * (dx - self.dx)
        self.x += self._a(self.mc + self.b * abs(self.dx), dt) * (x - self.x)
        return self.x


fx_f, fy_f = OneEuro(), OneEuro()
jx_f, jy_f = OneEuro(min_cutoff=1.5, beta=0.4), OneEuro(min_cutoff=1.5, beta=0.4)   # finger-vector smoothing
# 🧪 FEATURE SWITCHES (Alex 11/14: "take out all the features, just make moving the cursor feel good, then add stuff")
ENABLE_CLICKS = False   # 🤏 pinch click/drag + thumb-middle double / thumb-ring triple click
ENABLE_SCROLL = True    # ✌️ peace sign = 🛞 wheel scroll: move your hand away from where you made the V (Alex 11/14)
ENABLE_OLD_SCROLL = False   # the ✌️ / 🛞 middle-finger scrolls: off (they fought with thumb taps on the middle finger)
PEACE_ON, PEACE_OFF = 0.45, 0.35   # fingertips this far apart (hand-size units) to start / stay in peace scroll
ENABLE_PAUSE = False    # ✋ open palm 1.5 s = pause
ENABLE_TAPS = True      # 👆 thumb TAPS (Alex 11/14): thumb tip -> middle fingertip = RIGHT click,
                        #    thumb tip -> middle finger's middle knuckle (PIP joint) = LEFT BUTTON (held while the thumb stays)
TAP_ON, TAP_OFF = 0.30, 0.37   # touch / let-go distance (hand-size units, 3D). 11/14: let-go was 0.45 = a quick
                               # double-tap never lifted far enough to count the 2nd tap
TAP = {"armed": True, "frames": 0, "which": None}
TAP_LIFT = 0.06   # a fast re-tap only has to lift the thumb this far above its deepest touch (hand-size units)
TAP_LIFT_HOLD = 0.16   # ...but once the button has been held 0.3 s (dragging), it must lift this far to let go
TAP_TRACE_ON, TAP_TRACE = "tap_trace.on", "tap_trace.csv"   # create tap_trace.on to log thumb distances
CLICK_FREEZE, RELEASE_FREEZE = 0.35, 0.25   # seconds the cursor stays still after the button goes down / up
J_SPAN = 0.60       # full glide speed is reached this far from the center (hand-size units)
J_CURVE = 2.2       # speed curve: higher = slower near the middle (fine control), still fast at the edge
J_GLIDE = 2400      # screen pixels / second at full tilt
REL = {"cur": None, "last": None, "anchor": None}   # trackpad mode: where the cursor is + last knuckle spot (None = finger "lifted")
BOX_GAIN = 3.5     # inside the box: screen pixels per camera pixel of fingertip movement (lower = finer)
GAIN = 3.2          # screen pixels per camera pixel of hand movement (lower = less sensitive, more precise)
ACCEL_MAX = 3.5     # 11/14: stronger acceleration: fast flicks go up to 3.5x farther, slow moves stay precise
DEADZONE = 0.25     # ignore tiny hand tremors (camera px/frame). 11/14: was 0.6 = small in-box moves got eaten
# 🕹️ comfort box (Alex 11/14): keep your knuckle inside it = normal trackpad moves. Push past its edge and the cursor
# KEEPS gliding that way, faster the farther out you go (like a joystick), so you never run out of room.
COMFORT = [0.40, 0.385, 0.60, 0.615]   # x0, y0, x1, y1 in camera-picture fractions (drawn green). ✊✊ two quick fists, then point = re-centers on your hand
EDGE_SPEED = 2600   # screen pixels / second when your knuckle is ~0.2 of the picture past the edge
MULTI = {"mid": False, "ring": False}
# ☝️ POINT-UP = SCREEN MODE (Alex 11/14): index finger pointing straight up at the ceiling switches to the ORIGINAL
# mapping: this box of the camera picture IS the screen (hand position = cursor position, like touching a trackpad
# that is the size of your monitor). Point at the camera / sideways again = back to the finger joystick.
UP_BOX = (0.30, 0.35, 0.70, 0.75)   # x0, y0, x1, y1 camera fractions -> whole main screen (the original BOX)
L_ON, L_OFF = 0.55, 0.45   # 🤟 L sign: thumb tip this far from the index knuckle (hand-size units) to enter / stay
FINE_GAIN = 1.0           # pointer mode speed: 1.0 = the original trackpad (both screens fit in the orange box on the preview)
UP_ON, UP_OFF = 0.60, 0.40          # how far the fingertip is ABOVE the knuckle (hand-size units) to enter / leave
ax_f, ay_f = OneEuro(), OneEuro()   # own smoothing for screen mode
mx_f, my_f = OneEuro(min_cutoff=1.5, beta=0.4), OneEuro(min_cutoff=1.5, beta=0.4)   # glide: knuckle position smoothing
CENTER_BELOW = 0.07   # glide/scroll center sits this far below the fingertip (hand-size units; Alex 11/14:
                      # you start fully extended, so "up" had no room). Less than MOVE_DEAD = starting still never moves
MOVE_DEAD = 0.08   # glide: fingertip can drift this far (hand-size units) from its center before the cursor moves
MOVE_SPAN = 0.45   # glide: full speed this far from the center (fingertip: a small tilt)
sy_f = OneEuro(min_cutoff=1.0, beta=0.05)   # scroll smoothing
wx_f, wy_f = OneEuro(min_cutoff=1.5, beta=0.4), OneEuro(min_cutoff=1.5, beta=0.4)    # wheel-joystick smoothing
WHEEL_MAX = 2400    # 🛞 wheel: scroll units / second at full push (120 = one wheel notch)
WHEEL_DEAD = 0.08   # fingertip can drift this much (hand-size units) from where the wheel started before it scrolls
WHEEL_SPAN = 0.45   # full speed this far from the start point (fingertip)   # 🤏 thumb+middle = double-click, thumb+ring = triple-click (edge-triggered)


def lift():
    """✊ finger 'lifted' off the trackpad: cursor stays put; the next point starts fresh from there."""
    REL["last"] = None; REL["cur"] = None; REL["anchor"] = None; GLIDE["target"] = None

# 🧈 glide: the camera only gives 30 pictures/s, so jumping the cursor once per picture looked like a flipbook
# (Alex 11/14). A separate thread slides the cursor toward the latest target ~200 times/s instead.
import ctypes
from ctypes import wintypes
GLIDE = {"target": None}


class _MI(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("mi", _MI)]   # 40 bytes on 64-bit = what SendInput expects


def _move_to(x, y):
    """Real mouse-move INPUT (not SetCursorPos): window dragging, text selection etc. only follow real input events
    (Alex 11/14: dragging a window by its title bar froze)."""
    i = _INPUT(type=0, mi=_MI(int((x - VX) * 65535 / max(1, VW - 1)), int((y - VY) * 65535 / max(1, VH - 1)), 0,
                              0x0001 | 0x8000 | 0x4000, 0, 0))   # MOVE | ABSOLUTE | VIRTUALDESK (both monitors)
    ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(_INPUT))


def _glide():
    """Also lets the REAL mouse win (Alex 11/14: 'my normal mouse stops working'): if the cursor is somewhere we
    didn't put it, someone moved the physical mouse -> hand steering steps aside for 1.5 s and then picks up from there."""
    u32 = ctypes.windll.user32; pt = wintypes.POINT(); cur = None; sent = None
    while True:
        tgt = GLIDE["target"]
        u32.GetCursorPos(ctypes.byref(pt))
        if sent is not None and abs(pt.x - sent[0]) + abs(pt.y - sent[1]) > 4:      # physical mouse moved
            GLIDE["yield_until"] = time.time() + 1.5; GLIDE["target"] = None; REL["cur"] = None; REL["last"] = None
            cur = None; sent = None; tgt = None
        if tgt is None or time.time() < GLIDE.get("yield_until", 0) or time.time() < GLIDE.get("freeze_until", 0):
            cur = None; sent = None
        else:
            if cur is None:
                cur = [float(pt.x), float(pt.y)]
            cur[0] += (tgt[0] - cur[0]) * 0.22; cur[1] += (tgt[1] - cur[1]) * 0.22
            _move_to(cur[0], cur[1]); sent = (int(round(cur[0])), int(round(cur[1])))
        time.sleep(0.005)


threading.Thread(target=_glide, daemon=True).start()


def fingers_up(p):
    """[thumb, index, middle, ring, pinky] up? (tip farther from the wrist than the middle joint)"""
    w = p[0]
    # 3D (x, y AND depth z): a finger pointed straight AT the camera looks short in the flat picture, so 2D called it
    # "curled" and modes flickered between move / fist / scroll (seen in Alex's 11/14 test frames)
    d = lambda a: math.sqrt((p[a].x - w.x) ** 2 + (p[a].y - w.y) ** 2 + (p[a].z - w.z) ** 2)
    # index counts as up easily; the OTHER fingers must be clearly straight (11/14: a half-bent middle finger kept
    # switching pointing into scroll mode)
    STATUS["ratios"] = [round(d(t) / max(1e-6, d(t - 2)), 2) for t in (8, 12, 16, 20)]   # debug: tip/joint reach per finger
    out = [d(4) > d(3) * 1.05, d(8) > d(6) * 1.05] + [d(t) > d(t - 2) * 1.2 for t in (12, 16, 20)]
    # ✌️ fingers aimed AT the camera look short, so the middle finger often failed the 1.2 test (Alex 11/14: two fingers
    # after a high five came back as move mode). Second way to count it: middle tip right beside the index tip
    # (the two fingers held together) and still a bit reaching out.
    size = math.dist((p[0].x, p[0].y), (p[9].x, p[9].y)) or 1e-6
    together = math.dist((p[8].x, p[8].y), (p[12].x, p[12].y)) / size
    STATUS["tips_apart"] = round(together, 2)
    if out[1] and not out[2] and together < 0.40 and d(12) > d(10) * 1.03:
        out[2] = True
    # ✌️ 11/14 recording: aimed at the camera, sometimes the INDEX reads short (0.9-1.0) while the middle reads 1.1-1.3.
    # One-finger pointing keeps the middle at 0.75-0.94. So: middle clearly reaching + index not curled + ring/pinky
    # curled = two fingers, even if the index failed its own test.
    r = STATUS["ratios"]
    if r[1] > 1.05 and r[0] > 0.88 and r[2] < 1.05 and r[3] < 1.05:
        out[1] = out[2] = True
    return out


def l_sign(p, size, up):
    """🤟 L sign (Alex 11/14): thumb sticking OUT sideways + index pointing, middle/ring/pinky curled = fine control.
    Hysteresis so it doesn't flicker; a thumb resting on the middle finger (taps) is never an L."""
    # 11/14 correction (Alex): the THUMB doesn't matter (it only sticks out because it taps the middle finger to
    # click). POINTER finger up + pinky down = fine control. The ✌️ peace sign is checked before this, so a middle
    # finger that flickers up mid-tap still counts as fine control here.
    on = up[1] and not up[4]
    if not on:
        STATUS["_up_ref"] = None          # leaving fine mode: next time it picks up from the cursor again
    STATUS["_L"] = on
    return on


def point_up(p, size):
    """Index fingertip clearly ABOVE its knuckle and mostly vertical (with hysteresis so it doesn't flicker)."""
    up_by = (p[5].y - p[8].y) / size
    side = abs(p[8].x - p[5].x) / size
    on = STATUS.get("_up", False)
    on = (up_by > UP_OFF and up_by > side) if on else (up_by > UP_ON and up_by > side * 1.5)
    if not on:
        STATUS["_up_ref"] = None          # leaving trackpad mode: next time it picks up from the cursor again
    STATUS["_up"] = on
    return on


cx = cy = None; pinched = False; paused = False; palm_since = None; scroll_y = None; t0 = time.time()
print("hand control on. High five = lift finger off the trackpad." + (" Press Q in the preview to quit." if PREVIEW else " Ctrl+C to quit."))
SHOW = {"frame": None, "stop": False}


def track():
    """Camera + hand model + mouse in its OWN thread: dragging the preview window pauses the window's thread, and
    before this that froze tracking mid-drag (Alex 11/14: he wants to drag the preview around while we debug)."""
    global cx, cy, pinched, paused, palm_since, scroll_y
    while not SHOW["stop"]:
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.05); continue
        frame = cv2.flip(frame, 1)                                   # mirror: move right = cursor right
        res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)),
                                  int((time.time() - t0) * 1000))
        mode = "no hand"
        if res.hand_landmarks:
            p = res.hand_landmarks[0]
            up = fingers_up(p)
            size = math.dist((p[0].x, p[0].y), (p[9].x, p[9].y)) or 1e-6
            # 3D distance (MediaPipe z ~ same scale as x), thumb tip to the CLOSER of index tip / index last joint:
            # a pinch seen at an angle or with a bent fingertip still counts (11/14: clicks felt unreliable)
            d3 = lambda a, b: math.sqrt((p[a].x - p[b].x) ** 2 + (p[a].y - p[b].y) ** 2 + (p[a].z - p[b].z) ** 2)
            pinch = d3(4, 8) / size   # tip-to-tip only (the index middle joint came near the thumb when the finger dipped)
            # a FIST also brings thumb + index together: only count it as a pinch if the index finger is still reaching out
            if math.dist((p[8].x, p[8].y), (p[0].x, p[0].y)) / size < 0.9:   # was 1.2: that also blocked real pinches
                pinch = max(pinch, PINCH_OFF + 0.01)
            STATUS["_fist_frames"] = STATUS.get("_fist_frames", 0) + 1 if not any(up[1:]) else 0
            if ENABLE_TAPS:   # 👆 thumb taps on the middle finger (edge-triggered: one click per touch; let go to re-arm)
                d_tip, d_pip = d3(4, 12) / size, d3(4, 10) / size
                near = min(d_tip, d_pip)
                if not TAP["armed"]:
                    TAP["min"] = min(TAP.get("min", near), near)          # deepest point of this touch
                else:
                    TAP["peak"] = max(TAP.get("peak", 9.0), near)        # highest point since the last let-go
                # a new touch = close enough AND dipping back down from where the thumb lifted to (no phantom re-press
                # while a fast tap is still on its way up)
                if TAP["armed"] and near < TAP_ON and near < TAP.get("peak", 9.0) - TAP_LIFT:
                    which = "right" if d_tip <= d_pip else "left"
                    TAP["frames"] = TAP["frames"] + 1 if TAP["which"] == which else 1; TAP["which"] = which
                    quick = which == "left" and time.time() - TAP.get("last_left", 0) < 1.6
                    if TAP["frames"] >= (1 if quick else 2):                 # 2 frames = a real touch; a 2nd tap right after needs 1
                        tnow = time.time()
                        gap = tnow - TAP.get("last_left", 0)
                        if which == "left":
                            # 👆 knuckle = a REAL left button (Alex 11/14): thumb down = button down, keep it there = held
                            # (drag windows, select text), lift the thumb = button up.
                            if 0.45 <= gap < 0.9:
                                # 2nd tap within 1.6 s but slower than Windows' ~0.5 s double-click window (camera taps
                                # are slow): send a fast click first, so this press counts as the double-click's 2nd press
                                pyautogui.click(); TAP["last_left"] = 0; print("double click")
                            else:
                                TAP["last_left"] = tnow
                            # 🧊 freeze the cursor for a moment: pressing the thumb nudges the index finger, and that tiny
                            # move with the button down was selecting text on every click (Alex 11/14)
                            GLIDE["freeze_until"] = time.time() + CLICK_FREEZE; lift()
                            pyautogui.mouseDown(); TAP["button"] = True
                        else:
                            pyautogui.click(button="right"); print("right click")
                        TAP["armed"] = False; TAP["down_t"] = tnow
                        STATUS["last_click"] = which + " " + time.strftime("%H:%M:%S")
                elif not TAP["armed"] and (near > TAP_OFF or near > TAP.get("min", 0) + (
                        TAP_LIFT_HOLD if TAP.get("button") and time.time() - TAP.get("down_t", 0) > 0.3 else TAP_LIFT)):
                    # 🪟 held past 0.3 s = a drag: the thumb wobbles as the hand moves, so it has to lift a lot more to
                    # let go (tap trace 11/14: drags were dropping with the thumb still on the knuckle, at 0.18-0.31)
                    # ⚡ let go = back past TAP_OFF, OR (fast taps) lifted TAP_LIFT above the deepest point of the touch.
                    # Fast double/triple taps never get the thumb all the way back out at 30 fps (Alex 11/14).
                    TAP["min"] = 9.0
                    if TAP.get("button"):                                              # thumb lifted = button up
                        GLIDE["freeze_until"] = time.time() + RELEASE_FREEZE; lift(); pyautogui.mouseUp(); TAP["button"] = False
                    TAP["armed"] = True; TAP["frames"] = 0; TAP["which"] = None; TAP["peak"] = near
                elif TAP.get("button") and time.time() - TAP.get("down_t", 0) > 30:
                    pyautogui.mouseUp(); TAP["button"] = False; print("button released (30 s safety)")
                elif TAP["armed"] and near >= TAP_ON:
                    TAP["frames"] = 0; TAP["which"] = None
                STATUS["tap"] = [round(d_tip, 2), round(d_pip, 2)]
                if os.path.exists(TAP_TRACE_ON):   # 🔬 numbers only (no video): thumb distances per frame, for tuning taps
                    with open(TAP_TRACE, "a") as f:
                        f.write(f"{time.time():.3f},{d_tip:.3f},{d_pip:.3f},{int(TAP['armed'])},{int(bool(TAP.get('button')))}" + chr(10))
            # ✋ open palm held = pause toggle
            if ENABLE_PAUSE and all(up):
                palm_since = palm_since or time.time()
                if time.time() - palm_since > 1.5:
                    paused = not paused; palm_since = float("inf"); print("PAUSED" if paused else "RESUMED"); GLIDE["target"] = None
                mode = "palm"
            else:
                palm_since = None
            if paused or mode == "palm":
                lift()
            # 🤏2️⃣ / 🤏3️⃣ one-shot double / triple click: thumb on the MIDDLE or RING fingertip while the index points.
            # Repeating index pinches was hit-or-miss (camera can miss a quick re-pinch inside Windows' 0.5 s).
            if ENABLE_CLICKS and not paused and up[1] and not pinched:
                for key, tip, n in (("mid", 12, 2), ("ring", 16, 3)):
                    reach = math.dist((p[tip].x, p[tip].y), (p[0].x, p[0].y)) / size     # finger reaching out, not a fist
                    dd = d3(4, tip) / size
                    if not MULTI[key] and dd < 0.38 and reach > 1.15 and d3(4, 8) / size > PINCH_OFF:
                        pyautogui.click(clicks=n, interval=0.06); MULTI[key] = True
                        STATUS["_release_t"] = time.time(); print(f"{n}x click")
                    elif MULTI[key] and dd > 0.6:
                        MULTI[key] = False
                if MULTI["mid"] or MULTI["ring"]:
                    mode = "double" if MULTI["mid"] else "triple"
            # ✋ HIGH FIVE = finger OFF the trackpad (Alex 11/14): all 5 fingers up -> cursor stays put, real mouse is
            # free; point again and it picks up from wherever the cursor is. 2 frames in / 3 frames out = no flicker.
            five = all(up)
            STATUS["_five_n"] = STATUS.get("_five_n", 0) + 1 if five else 0
            STATUS["_unfive_n"] = 0 if five else STATUS.get("_unfive_n", 0) + 1
            if not STATUS.get("_lifted") and STATUS["_five_n"] >= 2: STATUS["_lifted"] = True
            elif STATUS.get("_lifted") and STATUS["_unfive_n"] >= 3: STATUS["_lifted"] = False
            if paused:
                mode = "paused"
                if pinched: pyautogui.mouseUp(); pinched = False
            elif STATUS.get("_lifted"):
                mode = "lifted (high five)"; scroll_y = None; lift(); STATUS["_up_ref"] = None; STATUS["_up"] = False
                for f in (fx_f, fy_f, jx_f, jy_f, ax_f, ay_f): f.x = None   # fresh smoothing = no leftover drift on return
                if pinched: pyautogui.mouseUp(); pinched = False
            elif (ENABLE_OLD_SCROLL and up[1] and up[2] and not up[3] and not up[4]
                  and (p[5].y - p[8].y) / size > 0.80 and (p[9].y - p[12].y) / size > 0.80
                  and not STATUS.get("_wheel_ref")):
                # ✌️ scroll = "hand of benediction" POINTING UP (Alex 11/14): index + middle straight up toward the ceiling,
                # ring + pinky curled. Pointing at the camera / downward never scrolls (it kept hijacking moving down)
                mode = "scroll"; lift(); STATUS["_up_ref"] = None; STATUS["_up"] = False   # trackpad picks up fresh after
                y = sy_f(p[9].y, time.time())                         # middle knuckle, smoothed (steadier than a fingertip)
                if scroll_y is not None:
                    # hand up = page up. Small moves add up instead of being thrown away (smoother than the old 15-step cutoff)
                    STATUS["_scroll_acc"] = STATUS.get("_scroll_acc", 0.0) + (scroll_y - y) * 4000
                    step = int(STATUS["_scroll_acc"] / 40) * 40
                    if step: pyautogui.scroll(step); STATUS["_scroll_acc"] -= step
                scroll_y = y
            elif ENABLE_SCROLL and up[1] and up[2] and not up[3] and not up[4] and (
                    STATUS.get("tips_apart", 0) > PEACE_ON or (STATUS.get("_wheel_ref") is not None and STATUS.get("tips_apart", 0) > PEACE_OFF)):
                # ✌️ trigger = PEACE SIGN (index + middle up and spread in a V; Alex 11/14). Everything below = the 🛞 wheel:
                # 🤙 trigger = PINKY out (Alex 11/14), not the middle finger: thumb taps bend the middle finger, so the
                # old trigger kept flipping glide <-> scroll. Everything below is the same 🛞 wheel as before.
                # 🛞 WHEEL (Alex 11/14 v2): index + middle pointed at the camera = holding the scroll wheel. Steer by MOVING
                # THE HAND up/down from where it was when you made the gesture (finger TILT aimed at the camera read too
                # noisy). Farther = faster. Sticky: stays in wheel until the middle finger clearly drops.
                mode = "wheel"; lift(); STATUS["_up_ref"] = None; STATUS["_up"] = False; scroll_y = None
                now = time.time()
                # reference = the INDEX knuckle where you made the gesture (Alex 11/14). Below it = scroll down,
                # above = up, left/right = sideways scroll. Farther from it = faster.
                hx, hy = wx_f(p[8].x, now), wy_f(p[8].y, now)   # 11/14: FINGERTIP (Alex: fine control without moving the arm)
                if STATUS.get("_wheel_ref") is None:
                    STATUS["_wheel_ref"] = (hx, hy + CENTER_BELOW * size * 640 / 480); STATUS["_wheel_t"] = now   # center a bit below the tip
                dt = min(0.1, now - STATUS.get("_wheel_t", now)); STATUS["_wheel_t"] = now
                dvy = (STATUS["_wheel_ref"][1] - hy) / size * 480 / 640       # + = hand moved up
                dvx = (hx - STATUS["_wheel_ref"][0]) / size                   # + = hand moved right
                for key, dv, fn in (("_scroll_acc", dvy, pyautogui.scroll), ("_hscroll_acc", dvx, pyautogui.hscroll)):
                    if abs(dv) > WHEEL_DEAD:
                        sp = min(1.0, (abs(dv) - WHEEL_DEAD) / WHEEL_SPAN) ** J_CURVE * WHEEL_MAX * dt
                        STATUS[key] = STATUS.get(key, 0.0) + (sp if dv > 0 else -sp)
                        step = int(STATUS[key] / 40) * 40
                        if step: fn(step); STATUS[key] -= step
                STATUS["wheel"] = [round(dvx, 2), round(dvy, 2)]
            elif l_sign(p, size, up):
                # ☝️ screen-trackpad mode (Alex 11/14 v2): same SPEED as the original "box = screen" mapping, but RELATIVE,
                # like a real trackpad: it picks up wherever the cursor already is (either monitor, no teleport to the
                # middle) and only your hand's MOVEMENT moves it. Whole desktop, both screens.
                # 🤟 L SIGN = FINE CONTROL (Alex 11/14): the hand moves the cursor directly, like a trackpad, at FINE_GAIN
                # of the old screen-trackpad speed, for precise aiming. (Was triggered by pointing straight up.)
                scroll_y = None; mode = "fine (pointer)"
                if REL.get("anchor") is not None: lift()             # joystick starts fresh when you come back
                now = time.time()
                kx, ky = ax_f(p[5].x, now), ay_f(p[5].y, now)        # smoothed knuckle, camera fractions
                yielding = time.time() < GLIDE.get("yield_until", 0)
                if STATUS.get("_up_ref") is None or yielding:         # (re)start: grab where the cursor IS right now
                    _pt = wintypes.POINT(); ctypes.windll.user32.GetCursorPos(ctypes.byref(_pt))
                    STATUS["_up_ref"] = (kx, ky, float(_pt.x), float(_pt.y))
                    if yielding: GLIDE["target"] = None
                else:
                    rx, ry, cx0, cy0 = STATUS["_up_ref"]
                    gx = SW / (UP_BOX[2] - UP_BOX[0]) * FINE_GAIN; gy = SH / (UP_BOX[3] - UP_BOX[1]) * FINE_GAIN
                    tx = float(np.clip(cx0 + (kx - rx) * gx, VX, VX + VW - 1))
                    ty = float(np.clip(cy0 + (ky - ry) * gy, VY, VY + VH - 1))
                    # hit a screen edge: slide the reference so moving back responds right away (no "debt")
                    STATUS["_up_ref"] = (rx, ry, cx0 + (tx - (cx0 + (kx - rx) * gx)), cy0 + (ty - (cy0 + (ky - ry) * gy)))
                    GLIDE["target"] = (tx, ty)
            elif up[1] and up[4]:   # 🤘 GLIDE = POINTER + PINKY UP (Alex 11/14): no pinky = the cursor never glides, so an L or a
                          # half-made gesture that flickers for a frame can't start gliding by accident
                # ☝️ move (+ 🤏 pinch). A finger dipping down for a moment (bottom of a circle) can LOOK like a fist for a
                # frame or two: keep moving unless the fist lasts 4+ frames (Alex 11/14)
                scroll_y = None; mode = "move"
                # steer with the INDEX KNUCKLE (landmark 5), not the fingertip: the tip dips toward the thumb when you
                # pinch, which made the cursor slide down on every click (Alex 11/14). The knuckle stays put.
                # 🖱️ TRACKPAD STYLE (Alex 11/14): the hand moves the cursor RELATIVE to where it is, like a laptop
                # trackpad. Make a ✊ fist to "lift your finger", move your hand back, point again, keep going.
                now = time.time()
                kx, ky = fx_f(p[8].x * 640, now), fy_f(p[8].y * 480, now)     # 11/14: INDEX FINGERTIP (finer control; was the knuckle)
                # 🔒 click lock: as the fingers close in for a pinch (and for 0.3 s after it lands), freeze the cursor so
                # the click lands where you aimed. Keep pinching longer than that and it becomes a drag (cursor follows).
                closing = ENABLE_CLICKS and (not pinched and pinch < PINCH_ON + 0.18) or (pinched and now - STATUS.get("_pinch_t", 0) < 0.15) \
                    or (not pinched and now - STATUS.get("_release_t", 0) < 0.45)   # stay put after a click so a 2nd/3rd pinch = double/triple click (11/14)
                STATUS["_in_fist"] = False
                yielding = time.time() < GLIDE.get("yield_until", 0)
                # 🎯 REFERENCE GLIDE (Alex 11/14): like the scroll wheel. Where your hand is when you start pointing = the
                # center (drawn as crosshair lines). Move your hand away from it = the cursor glides that way, faster the
                # farther you go; back inside the small box = cursor stops. ✊ fist / hand out of view = new center next time.
                hx, hy = mx_f(p[8].x, now), my_f(p[8].y, now)   # 11/14: FINGERTIP (Alex: fine control without moving the arm)
                if STATUS.get("_move_ref") is None:
                    STATUS["_move_ref"] = (hx, hy + CENTER_BELOW * size * 640 / 480)   # center a bit below the tip
                dxv = (hx - STATUS["_move_ref"][0]) / size
                dyv = (hy - STATUS["_move_ref"][1]) / size * 480 / 640     # + = hand moved down (screen y grows down)
                REL["neutral"] = None
                mag = math.hypot(dxv, dyv)
                offx, offy = 0.0, 0.0   # 11/14: INSIDE the circle the cursor stays STILL (stability); only outside it glides
                if yielding or REL.get("anchor") is None or REL.get("cur") is None:   # (re)start where the cursor IS: no jump
                    _pt = wintypes.POINT(); ctypes.windll.user32.GetCursorPos(ctypes.byref(_pt))
                    REL["cur"] = [float(_pt.x), float(_pt.y)]; REL["anchor"] = [_pt.x - offx, _pt.y - offy]
                    if yielding: GLIDE["target"] = None
                dt = min(0.1, now - STATUS.get("_edge_t", now)); STATUS["_edge_t"] = now
                if closing:                                                  # 🔒 keep the cursor still while clicking
                    REL["anchor"] = [REL["cur"][0] - offx, REL["cur"][1] - offy]
                elif not yielding:
                    if mag > MOVE_DEAD and not pinched:                      # 🚀 hand away from the center: glide that way
                        sp = min(1.0, (mag - MOVE_DEAD) / MOVE_SPAN) ** J_CURVE * J_GLIDE * dt
                        REL["anchor"][0] += dxv / mag * sp; REL["anchor"][1] += dyv / mag * sp; mode = "glide"
                    cx_, cy_ = REL["anchor"][0] + offx, REL["anchor"][1] + offy
                    ccx, ccy = float(np.clip(cx_, VX, VX + VW - 1)), float(np.clip(cy_, VY, VY + VH - 1))
                    REL["anchor"][0] += ccx - cx_; REL["anchor"][1] += ccy - cy_       # no "debt" past the screen edge
                    REL["cur"] = [ccx, ccy]
                STATUS["joy"] = [round(dxv, 2), round(dyv, 2)]
                if not yielding: GLIDE["target"] = tuple(REL["cur"])
                STATUS["_pinch_frames"] = STATUS.get("_pinch_frames", 0) + 1 if pinch < PINCH_ON else 0
                if ENABLE_CLICKS and not pinched and STATUS["_pinch_frames"] >= 2: pyautogui.mouseDown(); pinched = True; STATUS["_pinch_t"] = now   # 2 frames in a row = real pinch
                elif pinched and pinch > PINCH_OFF: pyautogui.mouseUp(); pinched = False; STATUS["_release_t"] = now
                if pinched: mode = "pinch"
            else:
                scroll_y = None; lift(); mode = "fist (lifted)" if not any(up[1:]) else "idle"
                if not any(up[1:]) and STATUS["_fist_frames"] >= 4 and not STATUS.get("_in_fist"):   # a REAL new fist (4+ frames, not a flicker)
                    STATUS["_in_fist"] = True; tnow = time.time()
                    if tnow - STATUS.get("_fist_t", 0) < 1.3: STATUS["_recenter"] = True   # ✊✊ 2 fists quickly = re-center
                    STATUS["_fist_t"] = tnow
        else:
            lift()                                                   # hand gone: stop steering (real mouse works again)
            STATUS["_up_ref"] = None; STATUS["_up"] = False         # hand back = trackpad picks up from the cursor
            scroll_y = None; STATUS["_scroll_acc"] = 0.0             # no scroll jump when the hand comes back
            if pinched: pyautogui.mouseUp(); pinched = False
            if TAP.get("button"): pyautogui.mouseUp(); TAP["button"] = False   # hand gone = let go of the button
        if mode != "wheel": STATUS["_wheel_ref"] = None
        if mode not in ("move", "glide", "pinch"): STATUS["_move_ref"] = None   # pointing again later = a fresh center
        if mode != "peace scroll": STATUS["_peace_ref"] = None
        if time.time() < GLIDE.get("freeze_until", 0): lift()           # 🧊 click freeze: drop this frame's steering
        if TAP.get("button"): mode = f"{mode} + HOLD (button down)"   # show it on the preview
        STATUS.update(hand=bool(res.hand_landmarks), mode=mode, paused=paused,
                      fingers=(up if res.hand_landmarks else []), pinch=(round(pinch, 2) if res.hand_landmarks else None))
        nfr = STATUS.get("_n", 0) + 1; STATUS["_n"] = nfr
        if nfr % 30 == 0: STATUS["fps"] = round(30 / max(1e-3, time.time() - STATUS.get("_t", t0)), 1); STATUS["_t"] = time.time()
        if PREVIEW:
            h, w = frame.shape[:2]
            if mode in ("move", "glide") and STATUS.get("_move_ref") and res.hand_landmarks:   # 🎯 glide center (green)
                rx, ry = STATUS["_move_ref"]; sz = math.dist((res.hand_landmarks[0][0].x, res.hand_landmarks[0][0].y), (res.hand_landmarks[0][9].x, res.hand_landmarks[0][9].y)) or 1e-6
                c = (int(rx * w), int(ry * h))
                cv2.line(frame, (0, c[1]), (w, c[1]), (0, 200, 0), 1); cv2.line(frame, (c[0], 0), (c[0], h), (0, 200, 0), 1)
                k5 = res.hand_landmarks[0][8]   # arrow to the fingertip that steers
                cv2.arrowedLine(frame, c, (int(k5.x * w), int(k5.y * h)), (0, 200, 0), 2, tipLength=0.2)
                cv2.drawMarker(frame, c, (0, 200, 0), cv2.MARKER_CROSS, 18, 2)
                cv2.rectangle(frame, (int((rx - MOVE_DEAD * sz) * w), int((ry - MOVE_DEAD * sz * 640 / 480) * h)),
                              (int((rx + MOVE_DEAD * sz) * w), int((ry + MOVE_DEAD * sz * 640 / 480) * h)), (0, 200, 0), 1)
            if mode == "wheel" and STATUS.get("_wheel_ref"):   # 🛞 wheel center + the no-scroll zone around it
                rx, ry = STATUS["_wheel_ref"]; sz = math.dist((res.hand_landmarks[0][0].x, res.hand_landmarks[0][0].y), (res.hand_landmarks[0][9].x, res.hand_landmarks[0][9].y)) or 1e-6
                c = (int(rx * w), int(ry * h))
                cv2.line(frame, (0, c[1]), (w, c[1]), (255, 0, 255), 1)      # ── above = scroll up, below = down
                cv2.line(frame, (c[0], 0), (c[0], h), (255, 0, 255), 1)      # │  left / right = sideways
                k5 = res.hand_landmarks[0][8]   # arrow to the fingertip that steers
                cv2.arrowedLine(frame, c, (int(k5.x * w), int(k5.y * h)), (255, 0, 255), 2, tipLength=0.2)   # where you are now
                cv2.drawMarker(frame, c, (255, 0, 255), cv2.MARKER_CROSS, 18, 2)
                cv2.rectangle(frame, (int((rx - WHEEL_DEAD * sz) * w), int((ry - WHEEL_DEAD * sz * 640 / 480) * h)),
                              (int((rx + WHEEL_DEAD * sz) * w), int((ry + WHEEL_DEAD * sz * 640 / 480) * h)), (255, 0, 255), 1)
            if mode.startswith("fine") and STATUS.get("_up_ref"):
                # ☝️ the REAL trackpad area: where your knuckle has to go to reach each edge of the desktop from right now
                # (both monitors; the thin line = where the main screen ends). Moves with you as you hit edges.
                rx, ry, cx0, cy0 = STATUS["_up_ref"]
                gx = SW / (UP_BOX[2] - UP_BOX[0]) * FINE_GAIN; gy = SH / (UP_BOX[3] - UP_BOX[1]) * FINE_GAIN
                x0 = rx + (VX - cx0) / gx; x1 = rx + (VX + VW - cx0) / gx
                y0 = ry + (VY - cy0) / gy; y1 = ry + (VY + VH - cy0) / gy
                cv2.rectangle(frame, (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h)), (255, 160, 0), 2)
                xm = rx + (SW - cx0) / gx                                # main screen's right edge (x = 0..SW)
                if x0 < xm < x1:
                    cv2.line(frame, (int(xm * w), int(y0 * h)), (int(xm * w), int(y1 * h)), (255, 160, 0), 1)
            if res.hand_landmarks:   # the knuckle that steers = a big white dot
                cv2.circle(frame, (int(res.hand_landmarks[0][8].x * w), int(res.hand_landmarks[0][8].y * h)), 8, (255, 255, 255), 2)   # tip = fine aim
                cv2.circle(frame, (int(res.hand_landmarks[0][5].x * w), int(res.hand_landmarks[0][5].y * h)), 9, (0, 140, 255), 3)      # knuckle = glide
            if res.hand_landmarks:
                for q in res.hand_landmarks[0]:
                    cv2.circle(frame, (int(q.x * w), int(q.y * h)), 3, (0, 220, 255), -1)
            cv2.putText(frame, mode.upper(), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                        (0, 0, 255) if paused else (0, 200, 0), 2)
            SHOW["frame"] = cv2.resize(frame, (480, 360))


worker = threading.Thread(target=track, daemon=True); worker.start()
try:
    placed = False
    while worker.is_alive():
        if PREVIEW and SHOW["frame"] is not None:
            cv2.imshow("Hand control (Q = quit)", SHOW["frame"])
            if not placed:                                           # start in the bottom-right corner, always on top
                try:
                    cv2.setWindowProperty("Hand control (Q = quit)", cv2.WND_PROP_TOPMOST, 1)
                    cv2.moveWindow("Hand control (Q = quit)", SW - 500, SH - 420)
                except Exception: pass
                placed = True
            if cv2.waitKey(15) & 0xFF in (ord("q"), ord("Q")): break
        else:
            time.sleep(0.05)
except KeyboardInterrupt:
    pass
finally:
    SHOW["stop"] = True; worker.join(timeout=2)
    if pinched: pyautogui.mouseUp()
    cap.release(); cv2.destroyAllWindows()
