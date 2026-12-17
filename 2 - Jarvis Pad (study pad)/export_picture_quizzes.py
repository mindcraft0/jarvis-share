"""Export a lecture's picture quizzes as ONE self-contained HTML GAME (images built in, compressed) to share with classmates.
One question at a time, points + streaks, progress bar, missed questions come back at the end (a "boss round").
  python export_picture_quizzes.py <out.html> "<title>" quiz1.json quiz2.json ..."""
import base64, html, io, json, sys
from pathlib import Path
from PIL import Image

D = Path(__file__).resolve().parent / "data"
out, title, files = sys.argv[1], sys.argv[2], sys.argv[3:]


def shrink(p):
    im = Image.open(p).convert("RGB")
    if im.width > 900: im = im.resize((900, int(im.height * 900 / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=72, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


imgs, qs = {}, []
for f in files:
    q = json.load(open(D / "quizzes" / f, encoding="utf-8"))
    topic = q.get("title", f).replace("🖼️", "").replace("🧸", "").strip()
    for it in q["items"]:
        src = it.get("img")
        if src and src not in imgs:
            p = D / src.lstrip("/")
            if p.exists(): imgs[src] = shrink(p)
        qs.append({"t": topic, "q": it["q"], "c": it["choices"], "a": int(it["a"]), "why": it.get("why", ""),
                   "baby": it.get("baby", ""), "traps": it.get("traps") or [], "img": src if src in imgs else None})

data = json.dumps({"imgs": imgs, "qs": qs}, ensure_ascii=False)
page = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__T__</title><style>
*{box-sizing:border-box}body{background:#12141b;color:#e5e7eb;font-family:Segoe UI,Arial,sans-serif;margin:0}
.wrap{max-width:820px;margin:0 auto;padding:16px}
.top{display:flex;gap:12px;align-items:center;flex-wrap:wrap;font-weight:600}
.pill{background:#1f2433;border-radius:999px;padding:6px 12px}.streak{color:#fbbf24}
.bar{height:10px;background:#1f2433;border-radius:999px;margin:10px 0 16px;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,#22c55e,#06b6d4);width:0;transition:width .3s}
.card{background:#1b1f2a;border-radius:16px;padding:16px;box-shadow:0 6px 24px #0006}
.topic{color:#93c5fd;font-size:13px;margin-bottom:6px}.q{font-size:18px;line-height:1.4}
.card img{display:block;max-width:100%;max-height:52vh;margin:12px auto;border-radius:10px;background:#fff}
.ch{display:block;width:100%;text-align:left;margin:8px 0;padding:12px 14px;border-radius:12px;border:2px solid #333a4a;background:#232838;color:#e5e7eb;font-size:16px;cursor:pointer;transition:transform .08s}
.ch:hover{transform:translateY(-1px);border-color:#4b5568}.ch.ok{background:#14532d;border-color:#22c55e}.ch.no{background:#7f1d1d;border-color:#ef4444;animation:shake .3s}
@keyframes shake{25%{transform:translateX(-6px)}75%{transform:translateX(6px)}}
.why{margin-top:12px;padding:12px;border-radius:12px;background:#1e293b;line-height:1.45}
.next{margin-top:12px;width:100%;padding:12px;border:0;border-radius:12px;background:#2563eb;color:#fff;font-size:17px;font-weight:700;cursor:pointer}
.pop{position:fixed;left:50%;top:18%;transform:translateX(-50%);font-size:34px;font-weight:800;pointer-events:none;animation:up .9s forwards}
@keyframes up{from{opacity:1;margin-top:0}to{opacity:0;margin-top:-60px}}
.big{font-size:42px;font-weight:800}.trap{margin-top:8px;padding:10px;border-radius:12px;background:#3b2a12;color:#fde68a}.conf{margin-top:10px;display:flex;gap:6px;align-items:center;flex-wrap:wrap}.conf button{padding:6px 12px;border-radius:8px;border:1px solid #475569;background:#1f2433;color:#e5e7eb;cursor:pointer}.tog{cursor:pointer;position:relative}.tog:hover::after{content:attr(data-tip);position:absolute;left:0;top:115%;width:260px;background:#0b0d12;border:1px solid #475569;color:#e5e7eb;font-weight:400;font-size:13px;padding:8px 10px;border-radius:8px;z-index:9;box-shadow:0 6px 18px #000a}.chrow{display:flex;gap:6px;align-items:center}.chrow .ch{flex:1}.xo{padding:8px 10px;border-radius:10px;border:1px solid #333a4a;background:#1b1f2a;color:#9aa4b8;cursor:pointer}.ch.off{text-decoration:line-through;opacity:.4}.ch.picked{border-color:#facc15}.ch.idk{border-style:dashed;color:#9aa4b8}
.start{max-width:420px;margin:40px auto;text-align:center}
</style></head><body><div class="wrap"><div id="app"></div></div>
<script>
const D=__DATA__;
__ENGINE__
</script></body></html>"""
page = page.replace("__T__", html.escape(title)).replace("__DATA__", data).replace("__ENGINE__", (Path(__file__).parent / "picture_game.js").read_text(encoding="utf-8"))
Path(out).write_text(page, encoding="utf-8")
print(out, f"{len(qs)} questions, {len(imgs)} images, {Path(out).stat().st_size/1e6:.1f} MB")
