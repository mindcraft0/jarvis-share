"""🔁 Replay a mic recording through the clap detector (no lights touched). Alex 11/30.
  python replay_claps.py claps_alex_1130.wav [--old] [--bright 0.12] [--ratio 6] [--min 0.03]
Prints every spike with its numbers and the clap groups (2 = lights, 3 = disco) the detector would act on.
--old = the brightness check from before 11/30 (first 10 ms block only, Hann-windowed)."""
import sys, wave
import numpy as np

opt = lambda k, d: float(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
RATIO, ABS_MIN, BRIGHT = opt("--ratio", 6.0), opt("--min", 0.03), opt("--bright", 0.12)
OLD = "--old" in sys.argv
RATE, BLOCK = 44100, 441
GAP_MIN, GAP_MAX, SETTLE = 0.15, 0.8, 0.85
FREQS = np.fft.rfftfreq(BLOCK, 1 / RATE); HIGH = FREQS > 2000

def brightness(x, windowed):
    x = x - x.mean()
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    sp = np.abs(np.fft.rfft(x * (np.hanning(len(x)) if windowed else 1))) ** 2
    return sp[f > 2000].sum() / max(sp.sum(), 1e-12)

w = wave.open(sys.argv[1]); a = np.frombuffer(w.readframes(w.getnframes()), dtype="int16").astype(float) / 32767
bg, claps, in_spike, spike_t, last_peak, groups, prev = 0.01, [], False, 0.0, 0.0, [], 1.0
ONSET = opt('--onset', 0 if OLD else 2.0)
for i in range(0, len(a) - BLOCK, BLOCK):
    x = a[i:i + BLOCK]; now = i / RATE
    rms = float(np.sqrt(np.mean(x * x)))
    if not in_spike:
        if rms > max(ABS_MIN, bg * RATIO) and rms > prev * ONSET:
            in_spike, spike_t, peak, blocks = True, now, rms, [a[max(0, i - BLOCK):i + BLOCK]]
            brt = brightness(x, True) if OLD else None
        else:
            bg = 0.995 * bg + 0.005 * rms
    else:
        peak = max(peak, rms)
        if len(blocks) < 4: blocks.append(x)
        if rms < peak * 0.3 or now - spike_t > 0.2:
            in_spike = False
            if not OLD: brt = brightness(np.concatenate(blocks), False)
            short = now - spike_t < 0.15
            if short and brt > BRIGHT:
                gap = spike_t - claps[-1] if claps else 99
                if claps and (gap < GAP_MIN or (OLD and peak < 0.35 * last_peak and gap <= GAP_MAX)):
                    print(f"{spike_t:6.2f}s   echo  peak {peak:.3f} gap {gap:.2f}"); continue
                if claps and gap > GAP_MAX: claps = []
                claps.append(spike_t); last_peak = peak
                print(f"{spike_t:6.2f}s   CLAP #{len(claps)} peak {peak:.3f} room {bg:.3f} bright {brt:.2f}")
            else:
                print(f"{spike_t:6.2f}s   no    peak {peak:.3f} short={short} bright {brt:.2f}")
    prev = rms
    if claps and now - claps[-1] > SETTLE and not in_spike:
        groups.append((round(claps[0], 2), len(claps))); print(f"        -> group of {len(claps)}"); claps = []
print("GROUPS:", groups, "| double claps:", sum(1 for g in groups if g[1] == 2), "| triples:", sum(1 for g in groups if g[1] == 3))
