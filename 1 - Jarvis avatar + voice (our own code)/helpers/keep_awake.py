"""Keep the PC awake (not the screen) until HH:MM so Jarvis Pad works from school over Tailscale. Usage: python keep_awake.py 18:00"""
import ctypes, datetime as dt, sys, time
t = dt.time(*map(int, sys.argv[1].split(":")))
until = dt.datetime.combine(dt.date.today(), t)
ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
while dt.datetime.now() < until:
    time.sleep(30)
