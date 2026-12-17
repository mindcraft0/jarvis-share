"""Records every change the remote sends (XInput + old-style joystick API) for N seconds."""
import ctypes
import sys
import time
from ctypes import wintypes

SECS = float(sys.argv[1]) if len(sys.argv) > 1 else 40


class XG(ctypes.Structure):
    _fields_ = [("b", wintypes.WORD), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class XS(ctypes.Structure):
    _fields_ = [("pkt", wintypes.DWORD), ("g", XG)]


class JOYINFOEX(ctypes.Structure):
    _fields_ = [(n, wintypes.DWORD) for n in ("dwSize", "dwFlags", "dwXpos", "dwYpos", "dwZpos", "dwRpos",
                                              "dwUpos", "dwVpos", "dwButtons", "dwButtonNumber", "dwPOV",
                                              "dwReserved1", "dwReserved2")]


xi = ctypes.windll.LoadLibrary("XInput1_4")
winmm = ctypes.windll.winmm
last = {}
end = time.time() + SECS
print(f"recording {SECS:.0f}s ... press the D-pad", flush=True)
while time.time() < end:
    for pad in range(4):
        s = XS()
        if xi.XInputGetState(pad, ctypes.byref(s)) == 0:
            g = s.g
            v = (g.b, g.lt, g.rt, g.lx // 4000, g.ly // 4000, g.rx // 4000, g.ry // 4000)
            if last.get(("x", pad)) != v:
                last[("x", pad)] = v
                print(f"{time.strftime('%H:%M:%S')} XInput pad{pad}: buttons=0x{g.b:04x} LT={g.lt} RT={g.rt} "
                      f"LX={g.lx} LY={g.ly} RX={g.rx} RY={g.ry}", flush=True)
    for j in range(16):
        ji = JOYINFOEX(dwSize=ctypes.sizeof(JOYINFOEX), dwFlags=0xFF)
        if winmm.joyGetPosEx(j, ctypes.byref(ji)) == 0:
            v = (ji.dwButtons, ji.dwPOV, ji.dwXpos // 4000, ji.dwYpos // 4000, ji.dwZpos // 4000,
                 ji.dwRpos // 4000, ji.dwUpos // 4000, ji.dwVpos // 4000)
            if last.get(("j", j)) != v:
                last[("j", j)] = v
                print(f"{time.strftime('%H:%M:%S')} joystick{j}: buttons=0x{ji.dwButtons:x} POV={ji.dwPOV} "
                      f"X={ji.dwXpos} Y={ji.dwYpos} Z={ji.dwZpos} R={ji.dwRpos} U={ji.dwUpos} V={ji.dwVpos}", flush=True)
    time.sleep(0.02)
print("done", flush=True)
