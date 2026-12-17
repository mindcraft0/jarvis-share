"""ðŸ‘ðŸ‘ Clap lights (Alex 11/6: "the classic double clap to turn them on and off").
Listens to the PC's microphone. A clap = a very short, sharp, loud, bright (lots of high-frequency) spike.
  ðŸ‘ðŸ‘   double clap â†’ lights toggle (any bulb on â†’ all OFF, else â†’ study light ON)
  ðŸ‘ðŸ‘ðŸ‘  triple clap â†’ disco on/off (disco.py, follows the music)

  python clap_lights.py                run (stop: create D:\\Projects\\lights\\stop_clap, or run with --stop)
  python clap_lights.py --calibrate    just print the mic level 10x/s so you can see claps vs room noise
  python clap_lights.py --stop         stop a running copy
Tuning: --ratio 6 (how much louder than the room a clap must be) Â· --min 0.05 (absolute loudness floor)
False-trigger guards: needs the exact clap rhythm (2-3 claps 0.15-0.8 s apart, then quiet), a bright click (not a thud or voice),
and it ignores claps while the PC's speakers are loud (claps in songs / the night scriptures)."""
import asyncio, json, subprocess, sys, threading, time
import urllib.request
from pathlib import Path

PAD = "http://127.0.0.1:8130"
def pad_up():
    try: urllib.request.urlopen(PAD + "/api/voice", timeout=2).read(); return True
    except Exception: return False
def disco_remote(cmd):
    """🪩 Tell the Disco remote page (pad server /disco) to play/pause. True = the page is open and got it."""
    try:
        st = json.loads(urllib.request.urlopen(PAD + "/api/disco", timeout=10).read())
        if cmd == "play" and not st.get("page_alive"): return False
        req = urllib.request.Request(PAD + "/api/disco", data=json.dumps({"action": cmd}).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read(); return bool(st.get("page_alive"))
    except Exception:
        return False
def remote_open():
    try: return bool(json.loads(urllib.request.urlopen(PAD + "/api/disco", timeout=5).read()).get("page_alive"))
    except Exception: return False
def jarvis_speaking():
    """True while Jarvis's voice is coming out of the speakers (so it doesn't count as 'music already playing')."""
    try: return bool(json.loads(urllib.request.urlopen("http://127.0.0.1:8100/voice_state", timeout=3).read()).get("speaking"))
    except Exception: return False
import numpy as np
import soundcard as sc

HERE = Path(__file__).parent
STOP, LOG = HERE / "stop_clap", HERE / "clap_lights.log"
PY = sys.executable
opt = lambda k, d: float(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
RATIO, ABS_MIN = opt("--ratio", 6.0), opt("--min", 0.015)   # 11/30: 0.03 -> 0.015 (Alex's 2nd clap is often ~0.02)
ONSET = opt("--onset", 2.0)   # 11/30: a new clap must JUMP up (2x the last 10 ms); a fading clap tail never does
BRIGHT = opt("--bright", 0.12)          # share of energy above 2 kHz (claps are crisp; this mic is dull, so the bar is low)
SPEAKER_LOUD = opt("--speaker", 0.06)          # ignore claps while the speakers play louder than this
RATE, BLOCK = 44100, 441                        # 10 ms blocks
GAP_MIN, GAP_MAX, SETTLE = 0.15, 0.8, 0.85      # clap rhythm (s)
FREQS = np.fft.rfftfreq(BLOCK, 1 / RATE)
HIGH = FREQS > 2000


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f: f.write(line + "\n")


speaker = {"rms": 0.0}
def watch_speakers():
    """Loudness of what the PC is playing (loopback), so claps inside songs don't count."""
    try:
        spk = sc.default_speaker(); lb = sc.get_microphone(spk.name, include_loopback=True)
        with lb.recorder(samplerate=RATE, channels=2, blocksize=4410) as rec:
            while True:
                x = rec.record(numframes=4410).mean(axis=1)
                speaker["rms"] = 0.7 * speaker["rms"] + 0.3 * float(np.sqrt(np.mean(x * x)))
    except Exception as e:
        log(f"speaker watch off ({type(e).__name__}); claps in music may trigger")


def lights_any_on():
    src = (HERE / "lights.py").read_text(encoding="utf-8").replace("asyncio.run(main(sys.argv[1:]))", "")
    g = {"__name__": "L", "__file__": str(HERE / "lights.py")}; exec(compile(src, "lights.py", "exec"), g)
    async def q():
        devs = await g["devices"]()
        return any(d.is_on for d in devs)
    return asyncio.run(q())


def chime(n):
    """Instant 'heard you' sound before the bulbs react (Alex 11/6). 2 claps = two quick blips, 3 claps = a little trill."""
    try:
        import winsound
        for f in ([880, 1175] if n == 2 else [784, 988, 1175, 1568]): winsound.Beep(f, 90)
    except Exception: pass


def act(n):
    spk_before = speaker['rms']   # measure BEFORE the chime (the chime itself made it look like music was playing)
    threading.Thread(target=chime, args=(n,), daemon=True).start()
    if (HERE / 'clap_learn').exists(): log(f'  LEARN: {n} claps heard (lights not touched)'); return   # calibration mode (Alex 11/6)
    if n == 2:
        try: on = lights_any_on()
        except Exception as e: log(f"state check failed ({e}); assuming ON"); on = True
        if on: (HERE / "stop_disco").touch(); time.sleep(1.5)   # disco would just turn them back on (Alex 11/6)
        subprocess.Popen([PY, str(HERE / "lights.py"), "off" if on else "study"] + (["all"] if on else []), creationflags=0x08000000)
        log(f"ðŸ‘ðŸ‘ double clap â†’ lights {'OFF' if on else 'ON (study)'}")
    elif n == 3:
        ps = "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'disco\\.py' } | Select-Object -ExpandProperty ProcessId"
        running = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
        if running:
            (HERE / "stop_disco").touch(); log("ðŸ‘ðŸ‘ðŸ‘ triple clap â†’ disco OFF")
            (HERE / 'stop_clap_music').touch()   # and stop the clap music (old ffplay player, if it's running)
            disco_remote("pause")                # 🪩 and pause the Disco remote page's music
        else:
            (HERE / "stop_disco").unlink(missing_ok=True)
            subprocess.Popen([PY, str(HERE / "disco.py"), "60"], creationflags=0x08000000); log("ðŸ‘ðŸ‘ðŸ‘ triple clap â†’ disco ON")
            # 🪩 Alex 11/8: "I did the triple clap but the remote didn't pop up". Jarvis was TALKING at that moment, so the speakers
            # counted as "music already playing" and the remote was skipped. Now the remote page ALWAYS opens; it only auto-plays when
            # nothing else is playing (Jarvis's own voice doesn't count as music).
            # Alex 11/8: ALWAYS open the remote; auto-play only when no other music is playing (Jarvis's voice doesn't count as music).
            quiet = spk_before < 0.01 or jarvis_speaking()
            if remote_open():
                if quiet: disco_remote("play"); log("  + Disco remote already open → play")
            elif pad_up():
                subprocess.Popen(["cmd", "/c", "start", "", "http://127.0.0.1:8130/disco" + ("?auto=1" if quiet else "")], creationflags=0x08000000)
                log(f"  + opened the Disco remote ({'auto-play: nothing else playing' if quiet else 'no auto-play: other music is playing'})")
            elif quiet:
                subprocess.Popen([PY, str(HERE / "clap_music.py")], creationflags=0x08000000); log("  + music on (ffplay fallback: pad server down)")


def main():
    if "--stop" in sys.argv: STOP.touch(); print("stop sent"); return
    STOP.unlink(missing_ok=True)
    calib = "--calibrate" in sys.argv
    threading.Thread(target=watch_speakers, daemon=True).start()
    mic = sc.default_microphone()
    log(f"listening on '{mic.name}' (ratio {RATIO}, min {ABS_MIN}){' CALIBRATE' if calib else ''}")
    bg, claps, in_spike, spike_t, last_print, last_peak, prev = 0.01, [], False, 0.0, 0.0, 0.0, 1.0
    last_x = np.zeros(BLOCK)
    with mic.recorder(samplerate=RATE, channels=1, blocksize=BLOCK) as rec:
        while not STOP.exists():
            x = rec.record(numframes=BLOCK)[:, 0]
            now = time.time()
            rms = float(np.sqrt(np.mean(x * x)))
            if calib and now - last_print > 0.1:
                print(f"mic {rms:.3f}  room {bg:.3f}  speakers {speaker['rms']:.3f}  {'#' * int(min(60, rms * 300))}", flush=True); last_print = now
            if not in_spike:
                if rms > max(ABS_MIN, bg * RATIO) and rms > prev * ONSET:
                    in_spike, spike_t, peak, blocks = True, now, rms, [last_x, x]
                else:
                    bg = 0.995 * bg + 0.005 * rms          # slow room-noise tracker (not updated during spikes)
            else:
                peak = max(peak, rms)
                if len(blocks) < 5: blocks.append(x)
                if rms < peak * 0.3 or now - spike_t > 0.2:   # spike over
                    in_spike = False
                    # 11/30: brightness of the WHOLE clap (was: only the first 10 ms block, Hann-windowed, which often read 0.00)
                    y = np.concatenate(blocks); y = y - y.mean(); sp = np.abs(np.fft.rfft(y)) ** 2
                    brt = float(sp[np.fft.rfftfreq(len(y), 1 / RATE) > 2000].sum() / max(sp.sum(), 1e-12)); ok_bright = brt > BRIGHT
                    short = now - spike_t < 0.15                # claps are short; voices/music hold
                    loud_spk = speaker["rms"] > SPEAKER_LOUD
                    if short and ok_bright and not loud_spk:
                        gap = spike_t - claps[-1] if claps else 99
                        # 11/30 (Alex: 'it worked, then one day it broke'): the old rule also called any 2nd clap < 35% as loud an 'echo',
                        # which threw away most real double claps. Echoes are now just spikes < 0.15 s after a clap (tails are handled by ONSET).
                        if claps and gap < GAP_MIN:
                            log(f"  (echo ignored: peak {peak:.3f}, {gap:.2f}s after a clap)"); continue   # room echo / clap ringing, not a new clap (Alex 11/6)
                        if claps and gap > GAP_MAX: claps = []
                        claps.append(spike_t); last_peak = peak
                        log(f"  clap #{len(claps)} peak {peak:.3f} room {bg:.3f} bright {brt:.2f}")
                    else:
                        log(f"  (not a clap: peak {peak:.3f} short={short} bright={brt:.2f} speakers_loud={loud_spk})")
            prev, last_x = rms, x
            if claps and now - claps[-1] > SETTLE and not in_spike:
                n, claps = len(claps), []
                if n in (2, 3) and not calib: threading.Thread(target=act, args=(n,), daemon=True).start()
                else: log(f"  {n} clap(s): no action")
    STOP.unlink(missing_ok=True); log("stopped")


if __name__ == "__main__":
    main()
