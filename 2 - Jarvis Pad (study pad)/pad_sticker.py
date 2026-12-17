"""🌟 Jarvis puts 3D stickers on Alex's page (Alex 11/7: "if I ask if I got a comp check right, put stickers on it").
Same kind of sticker as the 🌟 tray (Fluent 3D, data/media/stickers/<name>.png), saved in his marks so he can move/delete them with ✋.

  python pad_sticker.py --path "<pdf>" --page 35 check_mark_button:0.86:0.84 party_popper:0.92:0.70 [--w 0.07]
  each item = <sticker name>:<x>:<y>   (x, y = CENTER of the sticker, page fractions like the ⭐)
Good ones: check_mark_button ✅, cross_mark ❌, hundred_points 💯, party_popper 🎉, glowing_star 🌟, trophy 🏆, fire 🔥,
           clapping_hands 👏, flexed_biceps 💪, thumbs_up 👍, sparkles ✨, thinking_face 🤔, red_exclamation_mark ❗
"""
import argparse, hashlib, json, sys
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
ST = DATA / "media" / "stickers"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", required=True); ap.add_argument("--page", type=int, required=True)
    ap.add_argument("--w", type=float, default=0.07)
    ap.add_argument("items", nargs="+")
    a = ap.parse_args()
    mf = DATA / "marks" / (hashlib.md5(f"{a.path}|{a.page}".encode()).hexdigest()[:16] + ".json")
    marks = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    added = []
    for it in a.items:
        name, x, y = it.rsplit(":", 2); name = name.removesuffix(".png")
        if not (ST / f"{name}.png").is_file(): sys.exit(f"no sticker called {name} (see data/media/stickers)")
        x, y = float(x), float(y)
        marks.append({"t": "img", "src": f"/media/stickers/{name}.png", "x": round(x - a.w / 2, 4), "y": round(y - a.w / 2, 4), "w": a.w, "noframe": True})
        added.append(name)
    mf.write_text(json.dumps(marks))
    print(f"stickers on p{a.page}: {', '.join(added)}")

if __name__ == "__main__":
    main()
