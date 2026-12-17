"""🎶 Title / artist / album / length + a small cover picture for Alex's song folders (pad's 💿 player).
Reads the tags with ffprobe and pulls the embedded cover with ffmpeg (300 px jpg), cached in data/songmeta.json and
data/songart/. Only files not seen before are read, so re-running is quick. (Claude, 2026-10-26)
Usage: python song_meta.py        (pad_server also runs update() in the background when a folder has new songs)"""
import hashlib
import json
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
CACHE = DATA / "songmeta.json"
ART = DATA / "songart"
SONGS = {"mine": Path(r"C:\Users\YOU\Music\mp3"), "classical": Path(r"C:\Users\YOU\Music\classical\Spotify")}   # never X songs
NOWIN = 0x08000000                                  # CREATE_NO_WINDOW
_lock = threading.Lock()


# 💜 extra folders merged into a set (Alex 11/14: a family member's songs go in "My songs")
EXTRA = {"mine": []}   # Alex 11/16: back to just his own songs (was Music/<family member>/Spotify merged in)

def art_name(set_, f):
    return hashlib.md5(f"{set_}|{f}".encode()).hexdigest()[:16] + ".jpg"


BSL = chr(92)


def dirs(set_):
    return [SONGS[set_]] + EXTRA.get(set_, [])


def files(set_):
    seen = set()
    for d in dirs(set_):
        if d.is_dir():
            seen.update(p.name for p in d.iterdir() if p.suffix.lower() in (".mp3", ".m4a"))
    return sorted(seen)


def locate(set_, f):
    """The file named f in this set (main folder first, then any merged folder), or None. f must be a plain file name."""
    if not f or "/" in f or BSL in f or ".." in f:
        return None
    for d in dirs(set_):
        p = d / f
        if p.is_file():
            return p
    return None


def load():
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def read_one(set_, f):
    p = locate(set_, f) or (SONGS[set_] / f)
    title = f.rsplit(".", 1)[0]
    title = title[3:] if title[:2].isdigit() and title[2:3] == " " else title
    out = {"f": f, "title": title, "artist": "", "album": "", "dur": 0, "art": False}
    try:
        j = json.loads(subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_entries",
                                       "format=duration:format_tags=title,artist,album,album_artist:stream=codec_type",
                                       str(p)], capture_output=True, timeout=30, creationflags=NOWIN).stdout or b"{}")
        fmt = j.get("format", {})
        tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
        out["title"] = tags.get("title") or out["title"]
        out["artist"] = tags.get("artist") or tags.get("album_artist") or ""
        out["album"] = tags.get("album") or ""
        out["dur"] = round(float(fmt.get("duration") or 0))
        if any(s.get("codec_type") == "video" for s in j.get("streams", [])):
            dst = ART / art_name(set_, f)
            if not dst.exists():
                subprocess.run(["ffmpeg", "-v", "quiet", "-y", "-i", str(p), "-an", "-vf", "scale=300:300:force_original_aspect_ratio=decrease",
                                "-frames:v", "1", str(dst)], timeout=30, creationflags=NOWIN)
            out["art"] = dst.exists()
    except Exception:
        pass
    return out


def update():
    """Read any songs not in the cache yet (and drop deleted ones). Returns the cache."""
    with _lock:
        ART.mkdir(parents=True, exist_ok=True)
        cache = load()
        for set_ in SONGS:
            have = {m["f"]: m for m in cache.get(set_, [])}
            names = files(set_)
            todo = [f for f in names if f not in have]
            if todo:
                with ThreadPoolExecutor(8) as ex:
                    for m in ex.map(lambda f: read_one(set_, f), todo):
                        have[m["f"]] = m
            cache[set_] = [have[f] for f in names]
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        return cache


def meta(set_):
    """What the pad gets: cached tags, filename-only entries for anything new (and a background update for them)."""
    cache = load().get(set_, [])
    have = {m["f"] for m in cache}
    names = files(set_)
    if set(names) != have:
        threading.Thread(target=update, daemon=True).start()
        by = {m["f"]: m for m in cache}
        cache = [by.get(f) or {"f": f, "title": f.rsplit(".", 1)[0], "artist": "", "album": "", "dur": 0, "art": False} for f in names]
    return cache


if __name__ == "__main__":
    c = update()
    for k, v in c.items():
        print(k, len(v), "songs,", sum(m["art"] for m in v), "with covers")
