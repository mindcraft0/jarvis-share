"""Live (animated + drawable) Jarvis Notes page for the Jarvis Pad.
usage: python make_jnotes_live.py <body.html> "<Title>" <slug>
-> Games/jarvis_notes/<slug>.html (served by the pad at /games/jarvis_notes/<slug>.html), with the 🖊️ ink layer.
"""
import sys
from pathlib import Path
body, title, slug = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
G = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm\week 3\General\Games")
(G / "jarvis_notes").mkdir(exist_ok=True)
css = """
html,body{background:#262a33}
body{color:#eef0f4;font:17px/1.55 'Segoe UI',system-ui,sans-serif;margin:0;padding:16px 0 120px 18px}
.wrap{width:64%;max-width:none;margin:0}
/* ✍️ writing strip on the right (like the 'with writing space' decks) */
body{position:relative;min-height:100vh}
body::after{content:'';position:absolute;top:0;right:0;bottom:0;width:calc(36% - 30px);border-left:2px dashed #4a4f5c;background:repeating-linear-gradient(#22262e 0 39px,#2c313b 39px 40px);z-index:-1}
html{background:#262a33}body{background:transparent}
@media (max-width:560px){.wrap{width:100%}body::after{display:none}body{padding-right:18px}}
.cover{border-radius:16px;padding:20px 22px;margin-bottom:14px;background:linear-gradient(135deg,#3b1d5e,#1d3b5e)}
.cover h1{font-size:28px;margin:0}.cover p{margin:6px 0 0;color:#c9cfda}
section{background:#2e333d;border:1px solid #454b58;border-radius:14px;padding:14px 18px;margin:0 0 16px}
section.intro{border-color:#8e24aa}
h2{font-size:21px;margin:0 0 4px;color:#f4c76b}.src{color:#a3abb9;font-size:13px;margin:0 0 6px}
.fig svg{width:100%;height:auto;background:#1c202a;border-radius:12px;display:block;margin:6px 0}
svg{max-width:100%}.anim{color:#9fe6b4;font-size:14px;margin:2px 0 8px}
.baby{margin:8px 0}table{border-collapse:collapse;width:100%;font-size:15px;margin:6px 0}
td,th{border-bottom:1px solid #454b58;padding:6px 8px;text-align:left;vertical-align:top}th{color:#a3abb9}
.hook{background:#3a2f12;border-radius:8px;padding:7px 11px;margin:8px 0 4px}.bridge{background:#14324a;border-radius:8px;padding:6px 11px;margin:4px 0;color:#bfe3ff}.star{color:#ffd54f;margin:4px 0 0}
.toc{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px}.toc a{background:#3a3e4a;color:#eef0f4;text-decoration:none;border-radius:999px;padding:5px 11px;font-size:13.5px}
"""
import re
html = body.read_text(encoding="utf-8")
# give each section an id + build a table of contents from the h2s
n = 0
def tag(m):
    global n; n += 1; return f'<section id="c{n}"' + m.group(1)
html = re.sub(r"<section(\b[^>]*)", tag, html)
heads = re.findall(r'<section id="(c\d+)"[^>]*>\s*<h2>(.*?)</h2>', html, re.S)
toc = "".join(f'<a href="#{i}">{re.sub("<[^>]+>", "", h)[:34]}</a>' for i, h in heads)
page = (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Jarvis Notes · {title}</title><style>{css}</style></head><body><div class='wrap'>"
        f"<div class='cover'><h1>🎞️ Jarvis Notes · {title}</h1><p>Live version: diagrams move · draw with the pad's pens · tap a chip below to jump to a card</p></div>"
        f"<nav class='toc'>{toc}</nav>{html}</div><script src='../jarvis_ink.js'></script></body></html>")
out = G / "jarvis_notes" / f"{slug}.html"; out.write_text(page, encoding="utf-8")
print("live page", out, len(page) // 1024, "KB,", len(heads), "sections")
