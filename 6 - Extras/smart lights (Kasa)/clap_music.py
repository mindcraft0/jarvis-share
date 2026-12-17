"""🎵 Clap-disco music (Alex 11/6): shuffles Alex's clean song folder (the Jarvis Pad 'My songs' list, Music/mp3, never X songs)
on the PC speakers with ffplay, one song after another. Stop: create D:\\Projects\\lights\\stop_clap_music (clap_lights.py does that
on the disco-off triple clap)."""
import random, subprocess, time
from pathlib import Path
HERE = Path(__file__).parent
STOP = HERE / "stop_clap_music"
FFPLAY = r"C:\Users\YOU\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.0.1-full_build\bin\ffplay.exe"
SONGS = [f for f in Path(r"C:\Users\YOU\Music\mp3").iterdir() if f.suffix.lower() in (".mp3", ".m4a")]
STOP.unlink(missing_ok=True)
random.shuffle(SONGS)
for f in SONGS:
    if STOP.exists(): break
    p = subprocess.Popen([FFPLAY, "-nodisp", "-autoexit", "-loglevel", "quiet", str(f)], creationflags=0x08000000)
    while p.poll() is None:
        if STOP.exists(): p.kill(); break
        time.sleep(0.5)
STOP.unlink(missing_ok=True)
