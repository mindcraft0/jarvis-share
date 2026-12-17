"""🧮 Show math on Alex's pad calculator (Alex 11/30: "type the actual calculation into the calculator so I can see it").
  python pad_calc.py "\\frac{30}{100}\\div\\frac{10}{100}" "1-0.25" --note "RR then RRR"
Each argument = one calculator line, in the calculator's LaTeX (MathLive): \\frac{a}{b}, \\sqrt{x}, \\cdot, ^{2}, b=82 (store), f(x)=x^2.
The pad opens the Desmos-style 🧮 (if closed) and adds the lines under Alex's own; it evaluates them live.
Tip: a plain line like 30/100 is fine too (typed as written)."""
import json, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
note = sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
skip = {i for i, a in enumerate(sys.argv) if a == "--note"} | {i + 1 for i, a in enumerate(sys.argv) if a == "--note"}
lines = [a for i, a in enumerate(sys.argv) if i and i not in skip]
if not lines:
    sys.exit(__doc__)
(HERE / "data" / "goto.json").write_text(json.dumps({"id": time.time(), "calc": {"lines": lines, "note": note}}), encoding="utf-8")
print(f"pad calculator: {len(lines)} line(s) sent")
