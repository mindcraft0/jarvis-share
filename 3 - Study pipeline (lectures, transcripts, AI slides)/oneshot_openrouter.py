"""One-shot AI slides through OpenRouter (no ChatGPT tab needed) -> Alex's dark pad PDF.  Claude, 2026-10-23

Same prompt as hdm/general/"chunking prompt to make ai slides v2 (one-shot).txt", sent with every slide's text AND a
small picture of the slide to GPT-6.1 Sol (the model behind his ChatGPT one-shots). The model marks figures with
"🖼️ Slide N: ..." lines and this script drops the real slide picture in at each one.

  python oneshot_openrouter.py "<lecture folder>" "<lecture PDF>" "<prefix, e.g. cvp tbl 1>"

Writes in the lecture folder:
  build/<prefix>.md                      the model's lesson (kept, so a rebuild costs nothing: add --reuse)
  build/<prefix>.html                    light HTML with slide pictures
  <prefix> ai slides (one-shot, dark, with writing space).pdf
"""
import base64
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown
import pymupdf
import requests

HERE = Path(__file__).resolve().parent
SEM = HERE.parent.parent                                  # "OMS semester 1"
HDM_GENERAL = SEM / "hdm" / "general"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
MODEL = "openai/gpt-6.1-sol"
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in
           Path(r"D:\Projects\jarvis-avatar\.env").read_text(encoding="utf-8", errors="replace").splitlines()
           if l.startswith("OPENROUTER_API_KEY"))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass

FORMAT = """

FORMAT NOTES (for my study tool): write the whole lesson in Markdown. Start each chunk with a heading exactly like
"## 🎉 Chunk 3 of 8: <fun title>". Put every baby version on its own line starting "🧸 **Baby version:**". Put every
competency check on its own line starting "🧠 **Competency check:**". Use "### ⚡ Most high-yield one-liners" and
"### 📝 Chunk N quiz" headings. IMAGES: do NOT make images; instead, wherever a lecture figure or table helps, put a
line on its own like "🖼️ Slide 14: look at the red arrows showing ..." (real slide number = PDF page number); my tool
inserts the original slide picture there. Do this for every important figure. Recreate important tables as Markdown
tables. At the very end add "## 🔑 Answer key" with every chunk quiz's answers (letter + one short why).
ANKI-READY (these become his flashcards): write every 🧠 Competency check as a question with ONE short, specific answer (a term,
number, structure, direction, or yes/no plus the reason), not an open-ended essay prompt. Write every ⚡ one-liner as one complete,
self-contained fact sentence (no "it"/"this" pointing elsewhere) with the key term in **bold**. Keep each 🧸 vocab meaning to 14 words or fewer.
The slides follow, page by page, as text plus a picture of each slide."""

CSS = """<style>
@page { margin: 0; }
html,body{background:#1e1f22;color:#e3e3e6;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font:15px/1.55 -apple-system,"Segoe UI",sans-serif;margin:0}
main{padding:0.5in 0.55in}
h1,h2{color:#c9b8ff} h2{margin-top:1.6em;border-top:2px solid #3a3d44;padding-top:.6em} h3{color:#fff}
strong,b{color:#fff} a{color:#9fd3ff}
table{border-collapse:collapse;margin:.6em 0;width:100%} th,td{border:1px solid #3a3d44;padding:5px 8px;vertical-align:top}
th{background:#2f3140;color:#fff} tbody tr:nth-child(even) td{background:#25262b}
p.baby{background:#3a3220;color:#f3e6c8;border-radius:6px;padding:6px 10px} p.baby strong{color:#ffd27a}
p.check{color:#9fd8e8}
figure{margin:.7em 0;text-align:center;break-inside:avoid} figure img{max-width:78%;max-height:9in;border-radius:4px}
figure.zoom img{max-width:96%;background:#fff}
figcaption{color:#a8b0b5;font-size:13px}
pre,code{background:#2b2d31;color:#e3e3e6;white-space:pre-wrap}
</style>"""


def slide_png(doc, n, width):
    page = doc[n - 1]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(width / page.rect.width, width / page.rect.width))
    return pix.tobytes("jpeg", jpg_quality=70)


PROFILES = SEM / "general" / "Teacher profiles.md"


def teacher_notes(doc):
    """Sections of Teacher profiles.md whose 'Match' names appear on the lecture's first 3 slides."""
    if not PROFILES.exists():
        return ""
    head = (Path(doc.name).name + " " + " ".join(doc[i].get_text() for i in range(min(3, len(doc))))).lower()   # file names often carry the teacher
    out = []
    for sec in re.split(r"^## ", PROFILES.read_text(encoding="utf-8"), flags=re.M)[1:]:
        m = re.search(r"\*\*Match:\*\*\s*(.+)", sec)
        if m and any(n.strip().lower() in head for n in m.group(1).split(",") if len(n.strip()) > 3):
            out.append("## " + sec.strip())
    return "\n\n".join(out)


def figure(doc, n):
    """Best picture for 'Slide n': the figure zoomed in and sharp when the slide is mostly a picture area,
    else the whole slide. Returns (jpeg bytes, zoomed?)."""
    img, zoomed, _ = figure_clip(doc, n)
    return img, zoomed


def figure_clip(doc, n):
    """figure() plus the slide area it shows (pymupdf Rect in slide coordinates), for mapping marks onto the picture."""
    page = doc[n - 1]
    pr = page.rect
    boxes = [pymupdf.Rect(i["bbox"]) & pr for i in page.get_image_info()]
    boxes = [b for b in boxes if 0.04 * pr.get_area() < b.get_area() < 0.85 * pr.get_area()]   # no logos/icons, no full-slide backgrounds
    if boxes:
        u = boxes[0]
        for b in boxes[1:]:
            u |= b
        for dr in page.get_drawings():                                            # arrows, boxes and labels drawn over/next to the picture
            r = dr["rect"] & pr
            if r.intersects(u) and r.get_area() < 0.5 * pr.get_area():
                u |= r
        for blk in page.get_text("blocks"):                                       # short labels touching the picture belong to it
            b = pymupdf.Rect(blk[:4])
            if blk[6] == 0 and len(blk[4]) < 60 and b.intersects(pymupdf.Rect(u.x0 - 20, u.y0 - 20, u.x1 + 20, u.y1 + 20)):
                u |= b
        share = u.get_area() / pr.get_area()
        if 0.12 < share < 0.85:                                                   # a real figure, not a full-bleed background
            m = 0.02 * pr.width
            clip = pymupdf.Rect(u.x0 - m, u.y0 - m, u.x1 + m, u.y1 + m) & pr
            cx, cy = (u.x0 + u.x1) / 2, (u.y0 + u.y1) / 2
            for blk in page.get_text("blocks"):                                   # slide paragraphs that poke into the picture
                b = pymupdf.Rect(blk[:4])
                para = len(blk[4]) >= 60                                          # a sentence block is never a label, even when the
                if blk[6] != 0 or not b.intersects(clip) or (not para and (b & u).get_area() > 0.6 * b.get_area()):
                    continue                                                      # picture's box sits behind it (2026-10-25); labels stay
                bx, by = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2
                if abs(bx - cx) / u.width >= abs(by - cy) / u.height:             # trim the side the paragraph sits on
                    clip = pymupdf.Rect(max(clip.x0, b.x1 + 2), clip.y0, clip.x1, clip.y1) if bx < cx else pymupdf.Rect(clip.x0, clip.y0, min(clip.x1, b.x0 - 2), clip.y1)
                else:
                    clip = pymupdf.Rect(clip.x0, max(clip.y0, b.y1 + 2), clip.x1, clip.y1) if by < cy else pymupdf.Rect(clip.x0, clip.y0, clip.x1, min(clip.y1, b.y0 - 2))
            if clip.is_empty or clip.get_area() < 0.5 * u.get_area():
                return slide_png(doc, n, 1400), False, pr                         # trimming ate the figure: show the whole slide
            z = 1500 / clip.width
            return page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip).tobytes("jpeg", jpg_quality=82), True, clip
    return slide_png(doc, n, 1400), False, pr


def ask(doc, prompt, extra=""):
    content = [{"type": "text", "text": prompt + extra}]
    for i in range(len(doc)):
        content.append({"type": "text", "text": f"\n--- SLIDE {i + 1} (PDF page {i + 1}) ---\n{doc[i].get_text().strip()}"})
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(slide_png(doc, i + 1, 768)).decode()}})
    r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=1800,
                      headers={"Authorization": f"Bearer {KEY}"},
                      json={"model": MODEL, "max_tokens": 32000, "messages": [{"role": "user", "content": content}]})
    j = r.json()
    if "choices" not in j:
        sys.exit(f"OpenRouter error: {str(j)[:400]}")
    print("tokens:", j.get("usage"))
    return j["choices"][0]["message"]["content"]


FIG_CLIPS = {}                                            # slide -> crop used, saved as "<prefix> figures.json" (redbox_tape.py)


MATH_RE = re.compile(r"\\\[(.+?)\\\]|\$\$(.+?)\$\$|\\\((.+?)\\\)", re.S)   # \[..\]  $$..$$  \(..\)
KATEX = ('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.9/katex.min.css">'
         '<script src="https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.9/katex.min.js"></script>'
         '<script>addEventListener("DOMContentLoaded",()=>{document.querySelectorAll("[data-tex]").forEach(e=>{try{katex.render(e.dataset.tex,e,'
         '{displayMode:e.tagName==="DIV",throwOnError:false})}catch(x){e.textContent=e.dataset.tex}})})</script>'
         '<style>.katex{color:inherit;font-size:1.08em}div.math{margin:10px 0;overflow-x:auto}</style>')


def to_html(md, doc, title):
    # 🧮 math (Alex 11/9): markdown eats the backslashes in \[ \], so pull the math out first and let KaTeX draw it
    keep = []
    def stash(m):
        tex = next(g for g in m.groups() if g is not None).strip(); disp = m.group(3) is None
        keep.append(f'<{"div" if disp else "span"} class="math" data-tex="{html.escape(tex, quote=True)}">{html.escape(tex)}</{"div" if disp else "span"}>')
        return f"\n\nMATHX{len(keep) - 1}X\n\n" if disp else f"MATHX{len(keep) - 1}X"
    md = MATH_RE.sub(stash, md)
    body = markdown.markdown(md, extensions=["tables", "sane_lists"])
    body = re.sub(r"<p>MATHX(\d+)X</p>", lambda m: keep[int(m.group(1))], body)
    body = re.sub(r"MATHX(\d+)X", lambda m: keep[int(m.group(1))], body)
    def fig(m):                                           # "🖼️ Slide 14: look at ..." -> that line + the real slide picture
        line, n = m.group(1), int(m.group(2))
        if not 1 <= n <= len(doc):
            return m.group(0)
        img, zoomed, clip = figure_clip(doc, n)
        FIG_CLIPS[str(n)] = [round(v, 3) for v in clip]
        b64 = base64.b64encode(img).decode()
        cls = ' class="zoom"' if zoomed else ''
        return (f'<p>{line}</p><figure{cls}><img src="data:image/jpeg;base64,{b64}">'
                f'<figcaption>{"Figure zoomed from" if zoomed else "Original"} lecture slide {n}</figcaption></figure>')
    body = re.sub(r"<p>(🖼[^<]*?Slides?\s+(\d+)[^<]*)</p>", fig, body)
    body = re.sub(r"<p>(🧸 <strong>Baby version)", r'<p class="baby">\1', body)
    body = re.sub(r"<p>(🧠 <strong>Competency check)", r'<p class="check">\1', body)
    return f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>{CSS}{KATEX}</head><body><main>{body}</main></body></html>"


def main(folder, pdf, prefix, reuse=False):
    lec = Path(folder)
    build = lec / "build"
    build.mkdir(exist_ok=True)
    doc = pymupdf.open(lec / pdf)
    mdf = build / f"{prefix}.md"
    if reuse and mdf.exists():
        md = mdf.read_text(encoding="utf-8")
    else:
        prompt = (HDM_GENERAL / "chunking prompt to make ai slides v2 (one-shot).txt").read_text(encoding="utf-8") + FORMAT
        extra = ""                                        # lecture transcripts in the folder ride along (teacher's words)
        for t in sorted(lec.glob("*transcript.txt")):
            extra += f"\n\nLECTURE RECORDING TRANSCRIPT ({t.stem}) - use it for what the teacher emphasized:\n" + t.read_text(encoding="utf-8")
        for t in sorted(lec.glob("*practice*.txt")) + sorted(lec.glob("*handout*.txt")):   # 📎 Brightspace extras (Alex 11/3: use ALL the resources)
            if "first aid" in t.stem.lower():   # 📘 Alex's own First Aid copy (11/14): board framing, NOT extra lecture content
                extra += (f"\n\nFIRST AID STEP 1 REFERENCE ({t.stem}) - matching First Aid pages. Do NOT add topics the lecture doesn't cover. "
                          "Where the lecture covers something First Aid also has, add a short '📘 First Aid' line in the notes with its "
                          "mnemonic or high-yield framing (and page, e.g. FA PART 1 p112), and flag where First Aid differs from the slides:\n"
                          + t.read_text(encoding="utf-8")[:20000])
                continue
            extra += (f"\n\nCOURSE RESOURCE ({t.stem}) - the teacher's own practice questions/handout. Make sure the lesson teaches everything "
                      "needed to answer them, and emphasize what they test:\n" + t.read_text(encoding="utf-8")[:20000])
        if not extra:
            extra = "\n\nThere is no recording or self-test quiz for this lecture, so the slides and their notes are the whole source."
        prof = teacher_notes(doc)                          # how this teacher flags high-yield and what they test (general/Teacher profiles.md)
        if prof:
            extra = "\n\nTEACHER NOTES (use these to decide what to emphasize, card and quiz):\n" + prof + extra
        obj = lec / "objectives.txt"                       # optional: the lecture's learning objectives, every one must be taught
        if obj.exists():
            extra = "\n\nLEARNING OBJECTIVES (teach every one of these fully; the exam is written from them):\n" + obj.read_text(encoding="utf-8") + extra
        md = ask(doc, prompt, extra)
        mdf.write_text(md, encoding="utf-8")
    page = to_html(md, doc, prefix)
    (build / f"{prefix}.html").write_text(page, encoding="utf-8")
    (build / f"{prefix} figures.json").write_text(json.dumps(FIG_CLIPS), encoding="utf-8")   # where each picture was cropped
    tmp = Path(tempfile.gettempdir()) / "oneshot_pdf" / re.sub(r"\W+", "_", prefix)
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "dark.html").write_text(page, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=20000", f"--user-data-dir={tmp / 'profile'}",
                    f"--print-to-pdf={tmp / 'dark.pdf'}", (tmp / "dark.html").as_uri()], check=True, capture_output=True)
    out = lec / f"{prefix} ai slides (one-shot, dark, with writing space).pdf"
    subprocess.run([sys.executable, "-I", str(HDM_GENERAL / "slides_with_writing_space.py"), str(tmp / "dark.pdf"), str(out), "--dark"], check=True)
    print("->", out, "| words:", len(md.split()), "| chunks:", len(re.findall(r"^## 🎉 Chunk", md, re.M)))


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--reuse"]
    main(*a[:3], reuse="--reuse" in sys.argv)
