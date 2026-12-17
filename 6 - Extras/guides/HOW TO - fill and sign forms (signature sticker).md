# ✍️ HOW TO: fill out PDF forms and sign them with the user's signature

Your Jarvis can fill out real paperwork for the user (school forms, military/HR forms, reimbursement sheets, travel-card applications) and sign it with **a picture of the user's own signature**. This is how Alex's Jarvis did it, step by step, including the mistakes we learned from.

> ⚠️ The signature image is the user's private data. Keep it in the pad's `data/media/stickers/` folder (which is **git-ignored / never shared**). Never commit it, upload it, or put it in this repo.

---

## 1. Make the signature sticker (one time)

1. **Easiest way (what Alex did):** the user signs their name **big, in dark pen, on plain white paper**, snaps a **phone photo**, and sends it to Jarvis on **Discord** (the bot DM saves attachments to the PC). Signing on the Jarvis Pad with the pen tool works too.
   Photo tips: good light, no shadow across the paper, camera straight above, the signature filling most of the picture.
2. The AI "fixes it up" into a **clean, transparent PNG**:
   - Straighten it if the photo is tilted, and crop tightly around the ink.
   - Even out the lighting (paper photos are never pure white: subtract a blurred copy of the background, or use an adaptive threshold) so the paper becomes clean white.
   - Make the ink solid dark blue/black so it looks like a real pen.
   - Make every light pixel transparent (Pillow: convert to RGBA, set alpha = 0 where brightness > ~200, and alpha from darkness for the rest so the edges stay smooth).
   - Save it big (about 1400 px wide) so it stays sharp when printed: `data/media/stickers/000_my_signature_hq.png`. The `000_` prefix puts it first in the pad's 🌟 sticker tray.
3. Show it to the user on the pad and ask "does this look like your signature?"

## 2. Fill in the form

| What the form is | How to fill it |
|---|---|
| **PDF with real fillable boxes** (click a box and you can type) | `pymupdf` (`import fitz`): loop over `page.widgets()`, set `widget.field_value`, then `widget.update()`. Check boxes: set them to their "on" value. |
| **Flat PDF** (scanned, or no boxes) | Write text **on top**: `page.insert_text((x, y), text, fontsize=9)`, or `insert_textbox(rect, ...)` for wrapping. Find where to write from `page.get_text("words")` (label positions) and `page.get_drawings()` (the lines/boxes). |
| **Excel `.xls`** (old format) | `xlrd` + `xlutils.copy` + `xlwt` (keeps the formatting). For `.xlsx` use `openpyxl`. |
| **Word `.docx`** | `python-docx`, or fill it and export to PDF. |
| **Online form** (Microsoft Forms, Google Forms, portals) | Fill it in the browser with the browser tools, but **the user presses Submit** (or says "submit it" in chat after seeing the answers). |

Tips:
- Fill a **copy**. Never overwrite the original blank form.
- Pull the info from the user's own notes (their admin/IDs note) only when they asked you to fill **this** form.
- **Render the page to a PNG and look at it** before showing the user (`page.get_pixmap(dpi=150)`). Text that's too big, overlapping a line, or in the wrong box is the #1 problem.

## 3. Sign it (the careful part)

1. **Let the user choose the spot first:** open the filled (unsigned) PDF on the Jarvis Pad and drop the signature as a **movable sticker** (a marks entry `{"t":"img","src":"/media/stickers/000_my_signature_hq.png","x":..,"y":..,"w":..,"noframe":true}`). The user drags/resizes it to where it belongs with ✋.
2. Read back the sticker's x, y, w (page fractions) and **stamp it into the PDF** at that spot:
   `page.insert_image(fitz.Rect(x0, y0, x1, y1), filename=sig_png, keep_proportion=True)`. Height = width × (image height ÷ image width).
3. **Zoom check (required, before AND after):** render that area at **200 to 300 dpi** and look closely. **The ink must not touch any line or box.** Find the signature line with `page.get_drawings()` and keep the bottom of the ink about 3 pt above it. Low-res previews lie: Alex's Jarvis once said a signature was touching a line when it wasn't, and another time said it was fine when it wasn't. Zoom every time.
4. Save as a separate file: `... (SIGNED).pdf`. Keep the unsigned version too.

## 4. Things the USER does themselves (never the AI)

- 🔒 **Social Security numbers, passwords, bank/routing numbers, government ID numbers:** the AI leaves those boxes empty. The user types them in themselves (for example as a pad text mark, which the AI then bakes into the final PDF without reading it out loud or saving it anywhere else).
- ✉️ **Sending:** the AI drafts the email with the signed PDF attached and shows it. It sends **only after the user types "send it" in the chat.** Important forms (military, school, money) always get this check.
- A pasted picture of a signature is **not** a digital (CAC/certificate) signature. If an office needs a digital signature, tell the user.

## 5. Quick checklist for the AI

- [ ] Original blank form kept; working on a copy
- [ ] Every required box filled (compare against the form's own instructions)
- [ ] Private numbers left for the user
- [ ] Rendered and looked at the whole page
- [ ] Signature placed where the user chose; 200+ dpi zoom shows ink clears every line
- [ ] Signed + unsigned copies saved with clear names, in the user's admin folder
- [ ] Draft email shown; sent only after a typed "send it"
- [ ] Logged in the user's to-do / follow-up list (what was sent, to whom, what we're waiting on)
