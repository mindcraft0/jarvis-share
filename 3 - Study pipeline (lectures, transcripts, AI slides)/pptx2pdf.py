"""No PowerPoint on this PC: rebuild a .pptx as a simple PDF (one page per slide: title, text, pictures, tables, speaker notes)."""
import io, sys
from pptx import Presentation
from pptx.util import Emu
import pymupdf
from PIL import Image

src, dst = sys.argv[1], sys.argv[2]
prs = Presentation(src)
SW, SH = prs.slide_width, prs.slide_height
W, H = 960, 540
k = W / SW
doc = pymupdf.open()
FIX = str.maketrans({"“": "\"", "”": "\"", "‘": "'", "’": "'", "•": "-", "–": "-", "—": "-", "…": "...", " ": " "})
def shapes(sh_list):
    for sh in sh_list:
        if sh.shape_type == 6 and hasattr(sh, "shapes"):   # group
            yield from shapes(sh.shapes)
        else:
            yield sh
for n, slide in enumerate(prs.slides, 1):
    pg = doc.new_page(width=W, height=H)
    texts = []
    for sh in shapes(slide.shapes):
        try:
            x, y, w, h = (sh.left or 0) * k, (sh.top or 0) * k, (sh.width or 0) * k, (sh.height or 0) * k
        except Exception:
            continue
        if sh.shape_type == 13 or hasattr(sh, "image"):    # picture
            try:
                blob = sh.image.blob
                im = Image.open(io.BytesIO(blob)).convert("RGB"); bio = io.BytesIO(); im.save(bio, "PNG")
                pg.insert_image(pymupdf.Rect(x, y, x + w, y + h), stream=bio.getvalue(), keep_proportion=True)
            except Exception:
                pass
        elif getattr(sh, "has_table", False) and sh.has_table:
            rows = [" | ".join(c.text.strip() for c in r.cells) for r in sh.table.rows]
            pg.insert_textbox(pymupdf.Rect(x, y, x + max(w, 200), y + max(h, 60) + 200), "\n".join(rows), fontsize=8)
        elif getattr(sh, "has_text_frame", False) and sh.has_text_frame and sh.text_frame.text.strip():
            lines = []
            for p in sh.text_frame.paragraphs:
                t = "".join(r.text for r in p.runs).strip()
                if t: lines.append(("   " * p.level) + ("- " if p.level or len(sh.text_frame.paragraphs) > 1 else "") + t)
            fs = 16 if sh == getattr(slide.shapes, "title", None) else 10
            rect = pymupdf.Rect(x, y, x + max(w, 150), y + max(h, 30) + 120)
            pg.insert_textbox(rect, "\n".join(lines).translate(FIX), fontsize=fs, fontname="helv")
    if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
        pg.insert_textbox(pymupdf.Rect(10, H - 60, W - 10, H - 4), "Notes: " + slide.notes_slide.notes_text_frame.text.strip()[:600], fontsize=6, color=(.3, .3, .3))
    pg.insert_text((W - 40, H - 8), str(n), fontsize=8, color=(.5, .5, .5))
doc.save(dst)
print("pages", len(prs.slides))
