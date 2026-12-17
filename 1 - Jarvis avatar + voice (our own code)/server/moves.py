"""Stage 3: finding animations by name, expression names, and the mood table for /react.

Animations live in client/public/animations/{vrma, vrma_xr, mixamo}; only the top level of each folder is
scanned, earlier folders win on a tie. The FILE NAME is the move's name: <emote:wave> finds Waving.fbx.
"""
from __future__ import annotations

import random
import re
from pathlib import Path

ANIM_ROOT = Path(__file__).resolve().parent.parent / "client" / "public" / "animations"
FOLDERS = [("vrma", ".vrma"), ("vrma_xr", ".vrma"), ("mixamo", ".fbx")]

# words people (and Claude) naturally use -> the file that shows it
ALIASES = {
    "wave": "Waving", "hi": "Waving", "hello": "Waving", "bye": "Waving", "greet": "Greeting",
    "nod": "Nod Yes", "yes": "Nod Yes", "agree": "Thoughtful Head Nod", "no": "Shake Head No", "disagree": "Shake Head No",
    "cheer": "Cheering", "celebrate": "Cheering", "yay": "Cheering", "clap": "Clapping", "applause": "Clapping",
    "think": "Thinking", "hmm": "Thinking", "ponder": "Thinking", "talk": "Talking", "explain": "Talking",
    "dance": "Hip Hop Dance", "sad": "Sad Idle", "cry": "Crying", "angry": "Angry", "mad": "Angry",
    "surprise": "Surprised", "shock": "Surprised", "shy": "Bashful", "embarrassed": "Bashful",
    "excited": "Excited", "happy": "Happy", "relief": "Relieved", "sigh": "Relieved", "tired": "Yawn",
    "sleepy": "Yawn", "stretch": "Stretch", "thumbsup": "Extreme Thumbs Up", "thumbs": "Extreme Thumbs Up",
    "flip": "Backflip", "fistpump": "Fist Pump", "win": "Fist Pump", "kiss": "Kiss", "peace": "Peace_sign",
    "punch": "Cross Punch", "kick": "Flying Kick", "lookaround": "Look Around", "bored": "Check Nails Idle",
    "disappointed": "Disappointed", "loser": "Loser", "bow": "002_dogeza", "spin": "Spin", "pose": "Model_pose",
}

EXPRESSIONS = {"happy", "sad", "angry", "surprised", "relaxed", "sleepy", "yawn", "neutral"}
EXPR_ALIASES = {"joy": "happy", "fun": "happy", "smile": "happy", "excited": "happy", "proud": "happy",
                "sorrow": "sad", "upset": "sad", "worried": "sad", "mad": "angry", "annoyed": "angry",
                "shocked": "surprised", "wow": "surprised", "calm": "relaxed", "content": "relaxed",
                "tired": "sleepy", "drowsy": "sleepy", "none": "neutral", "normal": "neutral"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def catalog() -> dict[str, str]:
    """{normalized name: url} for every animation file, earlier folders first."""
    out: dict[str, str] = {}
    for folder, ext in FOLDERS:
        d = ANIM_ROOT / folder
        if d.is_dir():
            for f in sorted(d.glob(f"*{ext}")):
                out.setdefault(_norm(f.stem), f"/animations/{folder}/{f.name}")
    return out


def find_animation(name: str) -> str | None:
    """Best match for a move name: exact, alias, then starts-with, then contains, then shared words."""
    if not name:
        return None
    cat, key = catalog(), _norm(name)
    if key in cat:
        return cat[key]
    if key in ALIASES and _norm(ALIASES[key]) in cat:
        return cat[_norm(ALIASES[key])]
    for k, url in cat.items():
        if k.startswith(key) or key.startswith(k):
            return url
    for k, url in cat.items():
        if key in k:
            return url
    words = set(re.findall(r"[a-z]+", name.lower()))
    best = max(cat.items(), key=lambda kv: len(words & set(re.findall(r"[a-z]+", Path(kv[1]).stem.lower()))), default=None)
    if best and words & set(re.findall(r"[a-z]+", Path(best[1]).stem.lower())):
        return best[1]
    return None


def find_expression(name: str | None) -> str | None:
    if not name:
        return None
    n = name.strip().lower()
    n = EXPR_ALIASES.get(n, n)
    return n if n in EXPRESSIONS else None


# mood: moves to pick from, face, how long the face holds (ms), pop-up effects, stage light (fx/light/sound = stage 4)
MOODS = {
    "fire":      {"moves": ["Fist Pump", "Peace_sign", "Clapping", "Excited", "Happy", "Golf Chip", "Happy Idle"],
                  "face": "happy", "hold": 4000, "fx": ["sparkle", "fire"], "light": ("gold", 2500), "sound": "win_small"},
    "big_fire":  {"moves": ["Cheering", "Spin", "Backflip", "Hip Hop Dance", "Chicken Dance", "Extreme Thumbs Up"],
                  "face": "happy", "hold": 6000, "fx": ["confetti"], "light": ("party", 5000), "sound": "win_big"},
    "struggle":  {"moves": ["Crying", "Disappointed", "Sad Idle", "Shake Head No"],
                  "face": "sad", "hold": 5000, "fx": ["sweat", "gloom"], "light": ("blue", 5000), "sound": "fail"},
    "recovered": {"moves": ["Relieved", "Nod Yes", "Greeting", "Waving", "Hard Head Nod", "Happy Idle"],
                  "face": "relaxed", "hold": 3500, "fx": ["relief", "hearts"], "light": ("pink", 3000), "sound": "nice"},
    "break":     {"moves": ["Yawn"], "face": "yawn", "hold": 3800, "fx": ["zzz"], "light": ("sleepy", 7000), "sound": "sleepy"},
    "done":      {"moves": ["Clapping", "Cheering"], "face": "happy", "hold": 5000, "fx": ["confetti"], "light": ("party", 4500), "sound": "win_big"},
}
MOODS["break_nudge"] = MOODS["long_break"] = MOODS["break"]

_last = {"mood": None, "move": None}


def pick_mood(mood: str, force: str | None = None) -> dict | None:
    m = MOODS.get(mood)
    if not m:
        return None
    found = [u for u in (find_animation(n) for n in m["moves"]) if u]
    if len(found) > 1 and _last["mood"] == mood:      # don't repeat the same move twice in a row
        found = [u for u in found if u != _last["move"]] or found
    move = (find_animation(force) if force else None) or (random.choice(found) if found else None)
    _last.update(mood=mood, move=move)
    return {"move": move, "face": m["face"], "hold": m["hold"],
            "fx": random.choice(m["fx"]) if m["fx"] else None, "light": m["light"], "sound": m["sound"]}


# ---------------------------------------------------------------- sounds (stage 4)
# style "cute" = Kenney sounds (CC0, safe to share); "meme" = meme clips (personal use only, never committed);
# "mix" = either; "off" = silent. Files live in client/public/sfx/.
SFX_DIR = Path(__file__).resolve().parent.parent / "client" / "public" / "sfx"
SOUNDS = {
    "win_small": {"meme": ["rizz", "anime_wow", "let_him_cook", "giggle_anime", "giggle_cute"],
                  "cute": ["powerUp2", "confirmation_001", "pepSound1", "threeTone1"]},
    "win_big":   {"meme": ["yippee", "let_him_cook", "among_us", "anime_wow"], "cute": ["powerUp7", "powerUp11", "zapThreeToneUp"]},
    "fail":      {"meme": ["vine_boom", "bruh", "oh_no_no", "emotional_damage", "sad_violin", "metal_pipe", "spongebob_fail", "fahh", "huh_cat"],
                  "cute": ["highDown", "lowDown", "phaserDown2", "bong_001"]},
    "nice":      {"meme": ["giggle_cute", "giggle_anime", "rizz"], "cute": ["pepSound3", "glass_002", "confirmation_002"]},
    "sleepy":    {"meme": ["huh_cat"], "cute": ["question_001"]},
}
SFX_PATH = {"meme": "/sfx/meme/{}.mp3", "cute": "/sfx/kenney/{}.ogg"}
MOVE_SOUNDS = {"Chicken Dance": ("/sfx/dance/chicken_dance.mp3", 5000)}   # moves that bring their own music
CRY_SOUND = "/sfx/cry/baby_waah.mp3"


def pick_sound(category: str | None, move_url: str | None, style: str = "mix") -> list[dict]:
    """Sounds to play for a reaction: [{url, max_ms, delay_ms}] (only files that exist)."""
    if style == "off":
        return []
    out = []
    own = next((v for k, v in MOVE_SOUNDS.items() if move_url and k in move_url), None)
    if own:
        out.append({"url": own[0], "max_ms": own[1], "delay_ms": 0})
    elif category in SOUNDS:
        pool = [(st, f) for st, files in SOUNDS[category].items() for f in files if style in ("mix", st)]
        pool = [SFX_PATH[st].format(f) for st, f in pool if (SFX_DIR.parent / SFX_PATH[st].format(f).lstrip("/")).exists()]
        if pool:
            out.append({"url": random.choice(pool), "max_ms": 3000, "delay_ms": 0})
    if move_url and "Crying" in move_url and (SFX_DIR / "cry" / "baby_waah.mp3").exists():
        out.append({"url": CRY_SOUND, "max_ms": 3000, "delay_ms": 600})   # a real sob a beat later
    return out
