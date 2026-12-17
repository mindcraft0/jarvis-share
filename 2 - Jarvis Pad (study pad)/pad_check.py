"""Syntax-check pad.html's JavaScript (Claude, 2026-10-29). Run after EVERY pad.html edit: a broken script on the iPad = black screen.
   python pad_check.py            -> "JS OK" or the error (exit 1)
   python pad_check.py --restore  -> on error, put back the newest pad.html.bak-* that passes"""
import re, subprocess, sys, tempfile, pathlib, shutil
HERE = pathlib.Path(__file__).parent
def check(f):
    js = "\n".join(re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", f.read_text(encoding="utf-8"), re.S))
    t = pathlib.Path(tempfile.gettempdir()) / "padjs_check.mjs"; t.write_text(js, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(t)], capture_output=True, text=True, encoding="utf-8", errors="replace"); return r.returncode == 0, (r.stderr or "")[:1500]
ok, err = check(HERE / "pad.html")
if ok: print("JS OK"); sys.exit(0)
print(err)
if "--restore" in sys.argv:
    for b in sorted(HERE.glob("pad.html.bak-*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if check(b)[0]: shutil.copy2(b, HERE / "pad.html"); print("restored", b.name); break
sys.exit(1)
