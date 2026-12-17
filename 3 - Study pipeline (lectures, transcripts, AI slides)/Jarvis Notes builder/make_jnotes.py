"""Wrap a Jarvis Notes body fragment into a dark PDF in the lecture folder.
usage: python make_jnotes.py <body.html> "<Title>" "<out pdf path>"
"""
import sys, subprocess
from pathlib import Path
body, title, out = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3])
css = """
@page{size:letter;margin:0}
html,body{background:#262a33}
body{color:#eef0f4;font:13px/1.45 'Segoe UI',system-ui,sans-serif;margin:0;padding:10mm 72mm 10mm 10mm;background:linear-gradient(90deg,transparent calc(100% - 66mm),#4a4f5c calc(100% - 66mm),#4a4f5c calc(100% - 65.5mm),#22262e calc(100% - 65.5mm));-webkit-print-color-adjust:exact;print-color-adjust:exact}
.cover{border-radius:16px;padding:22px 24px;margin-bottom:14px;background:linear-gradient(135deg,#3b1d5e,#1d3b5e)}
.cover h1{font-size:30px;margin:0}.cover p{margin:6px 0 0;color:#c9cfda}
section{background:#2e333d;border:1px solid #454b58;border-radius:12px;padding:12px 16px;margin:0 0 12px;break-inside:avoid}
section.intro{border-color:#8e24aa}
h2{font-size:19px;margin:0 0 4px;color:#f4c76b}.src{color:#a3abb9;font-size:12px;margin:0 0 6px}
.fig svg{width:100%;height:auto;max-height:300px;background:#1c202a;border-radius:10px;display:block;margin:6px 0}
svg{max-width:100%}
.baby{margin:8px 0}table{border-collapse:collapse;width:100%;font-size:13px;margin:6px 0}
td,th{border-bottom:1px solid #454b58;padding:5px 7px;text-align:left;vertical-align:top}th{color:#a3abb9}
.hook{background:#3a2f12;border-radius:8px;padding:6px 10px;margin:8px 0 4px}.bridge{background:#14324a;border-radius:8px;padding:5px 10px;margin:4px 0;color:#bfe3ff}.star{color:#ffd54f;margin:4px 0 0}
.endpad{height:120mm;border:2px dashed #454b58;border-radius:12px;display:flex;align-items:flex-start;justify-content:center;padding-top:10px;color:#a3abb9}
"""
html = (f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>"
        f"<div class='cover'><h1>📘 Jarvis Notes · {title}</h1><p>Read top to bottom · circle-? anything fuzzy · mini-check on the last page</p></div>"
        + body.read_text(encoding="utf-8")
        + "<section class='endpad' style='break-before:page'>🧠 Mini-check sticky is pinned here: do it when you finish</section></body></html>")
tmp = body.with_name(body.stem + "_full.html"); tmp.write_text(html, encoding="utf-8")
chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
subprocess.run([chrome, "--headless=new", f"--print-to-pdf={out}", "--no-pdf-header-footer", tmp.as_uri()], check=True, capture_output=True, timeout=180)
import fitz
print("PDF", out, fitz.open(str(out)).page_count, "pages")
