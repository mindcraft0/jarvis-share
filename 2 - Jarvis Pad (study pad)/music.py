"""🎵 PC music -> iPad (Claude, 2026-10-20).

Alex plays YouTube Music on the PC (ad blocker there). This grabs what the PC is playing with WASAPI loopback
(Stereo Mix as a fallback), encodes it to MP3 with ffmpeg, and hands the same live stream to every listener
(pad_server serves it at /api/music.mp3, so the iPad hears it over Tailscale). Capture only runs while
someone is listening. Media keys (play/pause, next, previous) drive YouTube Music from the iPad.
"""
import ctypes
import os
import queue
import subprocess
import threading
import time

FFMPEG = r"C:\Users\YOU\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.0.1-full_build\bin\ffmpeg.exe"
RATE = 48000
_lock = threading.Lock()
_listeners = set()
_run = {"on": False}
GAIN = {"v": 0.49}   # 🔊 music-only volume from the pad slider (iPad Safari ignores volume on a live stream)
_recent = []   # last ~1.2 s of MP3: a new listener gets it at once, so Safari starts playing sooner


def _device():
    import sounddevice as sd
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and "Stereo Mix" in d["name"]:
            return i
    raise RuntimeError("no Stereo Mix input on this PC")


def _pump():
    """Capture -> ffmpeg -> every listener's queue, until nobody has listened for 20 s."""
    import sounddevice as sd
    ff = subprocess.Popen([FFMPEG, "-loglevel", "quiet", "-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "-",
                           "-c:a", "libmp3lame", "-b:a", "160k", "-f", "mp3", "-flush_packets", "1", "-"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=0x08000000)

    def read_out():
        while True:
            chunk = ff.stdout.read1(4096) if hasattr(ff.stdout, "read1") else ff.stdout.read(4096)
            if not chunk:
                return
            with _lock:
                _recent.append(chunk)
                while sum(map(len, _recent)) > 24000 and len(_recent) > 1:
                    _recent.pop(0)
                for q in list(_listeners):
                    try:
                        q.put_nowait(chunk)
                    except queue.Full:       # a stalled listener just drops audio
                        pass
    threading.Thread(target=read_out, daemon=True).start()

    pcm = queue.Queue()

    def write_in():
        while True:
            c = pcm.get()
            if c is None:
                return
            g = GAIN["v"]
            if g < 0.999:
                import numpy as np
                c = (np.frombuffer(c, dtype=np.int16) * g).astype(np.int16).tobytes()
            try:
                ff.stdin.write(c)
                ff.stdin.flush()
            except Exception:
                return
    threading.Thread(target=write_in, daemon=True).start()

    got = {"frames": 0}

    def cb(indata, frames, t, status):
        pcm.put_nowait(bytes(indata))
        got["frames"] += frames

    def pa_cb(indata, frames, t, status):
        cb(indata, frames, t, status)
        return (None, pa.paContinue)

    # WASAPI loopback = a clean digital copy of Windows' own mix (Stereo Mix sounded staticky). Stereo Mix only as a fallback.
    import pyaudiowpatch as pa
    p = pa.PyAudio()
    try:
        d = p.get_default_wasapi_loopback()
        src = p.open(format=pa.paInt16, channels=2, rate=RATE, input=True, input_device_index=d["index"],
                     frames_per_buffer=4800, stream_callback=pa_cb)
    except Exception:
        p.terminate()
        p = None
        src = sd.RawInputStream(samplerate=RATE, channels=2, dtype="int16", device=_device(), blocksize=4800, latency="high", callback=cb)
        src.start()
    idle, t0 = None, time.time()
    try:
        while True:
            time.sleep(0.05)
            # nothing playing = loopback goes quiet (no data at all): pad with silence so the iPad's stream keeps flowing
            behind = int((time.time() - t0) * RATE) - got["frames"]
            if behind > RATE // 5:
                pad = behind - RATE // 20
                pcm.put_nowait(bytes(pad * 4))
                got["frames"] += pad
            with _lock:
                n = len(_listeners)
            idle = None if n else (idle or time.time())
            if idle and time.time() - idle > 20:
                break
    finally:
        try:
            src.close()
            if p:
                p.terminate()
        except Exception:
            pass
        pcm.put(None)
        try:
            ff.stdin.close()
        except Exception:
            pass
        ff.kill()
        with _lock:
            _run["on"] = False
            _recent.clear()


def listen():
    """A queue that fills with MP3 bytes; call stop(q) when the listener goes away."""
    q = queue.Queue(maxsize=4000)   # ~100 s: dropping MP3 pieces garbles frames (static)
    with _lock:
        for c in _recent:
            q.put_nowait(c)
        _listeners.add(q)
        start = not _run["on"]
        _run["on"] = True
    if start:
        threading.Thread(target=_pump, daemon=True).start()
    return q


def stop(q):
    with _lock:
        _listeners.discard(q)


KEYS = {"play": 0xB3, "next": 0xB0, "prev": 0xB1}


def media_key(name):
    vk = KEYS[name]
    u = ctypes.windll.user32
    u.keybd_event(vk, 0, 1, 0)           # extended key down
    u.keybd_event(vk, 0, 1 | 2, 0)       # up


def open_player():
    os.startfile("https://music.youtube.com")
