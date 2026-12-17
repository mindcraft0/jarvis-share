"""Anki mirror: streams the desktop Anki window to Jarvis Pad and plays taps/keys back into it (Claude, 2026-10-20).

Runs on Alex's system Python (has Pillow); pad_server.py starts it on demand and proxies
  GET  /api/ankiview  -> http://127.0.0.1:8132/frame.jpg   (JPEG of the Anki window, even when covered)
  POST /api/ankiinput -> http://127.0.0.1:8132/input       {"type": "click", "x": .5, "y": .5} | {"type": "key", "keys": ["space"]}
                                                           | {"type": "scroll", "x": .5, "y": .5, "dy": -3}
Real add-ons, real reviewer: it's the actual window. Clicks move the PC's mouse for a moment.
"""
import ctypes
import ctypes.wintypes as wt
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image

PORT = 8132
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)      # real pixels, so window rects and clicks line up
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()
user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
KEYUP = 0x0002
VK = {"1": 0x31, "2": 0x32, "3": 0x33, "4": 0x34, "space": 0x20, "enter": 0x0D, "esc": 0x1B, "-": 0xBD, "z": 0x5A,
      "p": 0x50, "e": 0x45, "r": 0x52, "y": 0x59, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
      "F13": 0x7C, "F14": 0x7D, "F15": 0x7E, "F16": 0x7F, "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "d": 0x44, "s": 0x53}
EXTENDED = {0x25, 0x26, 0x27, 0x28}
lock = threading.Lock()


def anki_hwnd():
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if buf.value.endswith(" - Anki"):       # the main window ("User 1 - Anki"), not pop-ups like "Timer stopped."
                    found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)
    if not found:
        return None
    return max(found, key=lambda h: rect(h)[2] * rect(h)[3])   # biggest one = the main window


def rect(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def capture(max_w=1200, quality=60):
    hwnd = anki_hwnd()
    if not hwnd:
        return None, "Anki isn't open on the computer"
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 4)                     # SW_SHOWNOACTIVATE: un-minimize without stealing focus
        time.sleep(0.25)
    _, _, w, h = rect(hwnd)
    if w <= 0 or h <= 0:
        return None, "Anki window has no size"
    hdc = user32.GetWindowDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    user32.PrintWindow(hwnd, mdc, 2)                   # PW_RENDERFULLCONTENT: works for Qt/WebEngine even when covered

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]
    bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)
    img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
    if w > max_w:
        img = img.resize((max_w, round(h * max_w / w)), Image.BILINEAR)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality)
    return out.getvalue(), None


def focus(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)
    if user32.GetForegroundWindow() != hwnd:
        user32.keybd_event(0x12, 0, 0, 0)              # a tap of Alt lets a background app take focus
        user32.keybd_event(0x12, 0, KEYUP, 0)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.08)


def press(keys):
    codes = [VK[k] for k in keys if k in VK]
    for c in codes:
        user32.keybd_event(c, user32.MapVirtualKeyW(c, 0), 1 if c in EXTENDED else 0, 0)
    for c in reversed(codes):
        user32.keybd_event(c, user32.MapVirtualKeyW(c, 0), (1 if c in EXTENDED else 0) | KEYUP, 0)


def do_input(b):
    hwnd = anki_hwnd()
    if not hwnd:
        return "Anki isn't open"
    with lock:
        focus(hwnd)
        x0, y0, w, h = rect(hwnd)
        t = b.get("type")
        if t == "key":
            press(b.get("keys") or [])
        elif t in ("click", "scroll"):
            px, py = int(x0 + float(b["x"]) * w), int(y0 + float(b["y"]) * h)
            old = wt.POINT()
            user32.GetCursorPos(ctypes.byref(old))
            user32.SetCursorPos(px, py)
            if t == "click":
                user32.mouse_event(0x0002, 0, 0, 0, 0)
                user32.mouse_event(0x0004, 0, 0, 0, 0)
            else:
                user32.mouse_event(0x0800, 0, 0, int(float(b.get("dy", 0)) * 120), 0)   # WHEEL
            time.sleep(0.03)
            user32.SetCursorPos(old.x, old.y)
    return None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/frame.jpg"):
            q = 45 if "lo" in self.path else 60
            jpg, err = capture(quality=q)
            return self.send(200, jpg, "image/jpeg") if jpg else self.send(503, {"error": err})
        if self.path == "/ping":
            return self.send(200, {"ok": True})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        b = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/input":
            err = do_input(b)
            return self.send(200, {"ok": not err, "error": err})
        self.send(404, {"error": "not found"})


if __name__ == "__main__":
    print(f"Anki mirror on 127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
