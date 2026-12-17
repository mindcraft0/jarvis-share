"""🎯 Calibrate the finger joystick from Alex's real range (11/14). Jarvis calls out each direction; we sample the live
finger vector from hand_control.py's local status feed (numbers only, no images) and save the extremes to calib.json."""
import json, time, urllib.request
def say(t):
    try: urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8100/say", json.dumps({"text": t}).encode(), {"Content-Type": "application/json"}), timeout=15).read()
    except Exception as e: print("say failed", e)
def st():
    try: return json.loads(urllib.request.urlopen("http://127.0.0.1:8177/", timeout=1).read())
    except Exception: return {}
NEU = (0.0, -0.30)    # current neutral in hand_control.py (joy = raw - neutral)
out = {}
say("<emote:Nod Yes><expr:happy> Calibration time! Keep your hand where it usually rests. I will call a direction, push your finger as far as you comfortably can, and hold it.")
time.sleep(9)
for name, prompt in (("rest", "First, just relax your finger in its normal pointing spot. Hold."),
                     ("up", "Now point as far UP as you can. Hold."), ("down", "Now as far DOWN as you can. Hold."),
                     ("left", "Now as far LEFT as you can. Hold."), ("right", "Now as far RIGHT as you can. Hold.")):
    say("<emote:Thinking><expr:relaxed> " + prompt); time.sleep(4.5)
    xs = []
    t0 = time.time()
    while time.time() - t0 < 3.0:
        d = st()
        if d.get("hand") and d.get("joy"):
            xs.append((d["joy"][0] + NEU[0], d["joy"][1] + NEU[1]))
        time.sleep(0.1)
    out[name] = xs; print(name, len(xs), xs[-1] if xs else None)
say("<emote:Clapping><expr:happy> Got it, thank you! Crunching the numbers now.")
json.dump(out, open("calib_raw.json", "w"), indent=1); print("saved")
