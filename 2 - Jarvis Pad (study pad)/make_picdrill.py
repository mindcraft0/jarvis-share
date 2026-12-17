"""🦴 Picture Drill (Alex 11/9): a faithful clone of his MSK image-occlusion drills ("msk ils 4.html" engine/UI/modes/look),
filled with a lecture's high-yield pictures: every 🎯 Label Hunt tape on the pad PDF becomes a red-box mask on a crop of
that slide's figure. Modes: 🏷 names (labels hidden, name the box) and 📖 "what it is" (labels readable, the ringed
structure's description / clinical note from the Label Hunt explanations).

  python make_picdrill.py "<pad pdf path>" "<Drill name>" [--out "CVP/<Name>.html"] [--pin-page 1 --pin-x 0.8 --pin-y 0.58 ...]

Writes <hdm>/week 3/General/Games/<out> (self-contained: pictures are data URIs) and pins a 🦴 Picture Drill sticky
(t:'game', kind:'drill') on each --pin-page. Re-run = rebuild + replace the stickies. Needs the Label Hunts to exist
(make_picture_quizzes.py / redbox_tape.py) and the template "msk ils 4.html" (in Downloads, or --template)."""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
D = HERE / "data"
ROOT = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm")
GAMES = ROOT / "week 3" / "General" / "Games"
args = sys.argv[1:]
if len(args) < 2 or args[0].startswith("--"):
    sys.exit(__doc__)
rel, name = args[0], args[1]
opt = lambda k: [args[i + 1] for i, a in enumerate(args) if a == k]
out_rel = (opt("--out") or [f"CVP/{name} Picture Drill.html"])[0]
template = Path((opt("--template") or [r"C:\Users\YOU\Downloads\msk ils 4.html"])[0])
pins = list(zip(map(int, opt("--pin-page")), map(float, opt("--pin-x")), map(float, opt("--pin-y"))))
key = lambda pg: hashlib.md5(f"{rel}|{pg}".encode()).hexdigest()[:16] + ".json"

# ---------- 1. collect Label Hunt decks + their tapes ----------
decks = {}
for qf in D.glob("quizzes/*.json"):
    try: q = json.loads(qf.read_text(encoding="utf-8"))
    except ValueError: continue
    if q.get("type") == "io" and q.get("pdf") == rel and q.get("page"): decks[int(q["page"])] = q
pdf = pymupdf.open(ROOT / rel)
for pg in range(1, len(pdf) + 1):                # also io decks only pinned on the page (no pdf field)
    mf = D / "marks" / key(pg)
    if pg in decks or not mf.exists(): continue
    for m in json.loads(mf.read_text(encoding="utf-8")):
        if m.get("t") == "quiz" and m.get("kind") == "io" and (D / "quizzes" / m.get("file", "")).exists():
            decks[pg] = json.loads((D / "quizzes" / m["file"]).read_text(encoding="utf-8")); break

FAM = [("cavity", r"cavity|space|pleura|pericardi|mediastin|recess|sinus"), ("artery", r"arter|aort|trunk(?!.*(nerve|vagal|sympath))"),
       ("vein", r"vein|vena|azygos|venous"), ("nerve", r"nerve|vagus|vagal|phrenic|ganglion|sympath|plexus|splanchnic|laryngeal"),
       ("lymph", r"lymph|duct|chyl|cisterna"), ("airway", r"trache|bronch|carina|lung|lobe"), ("gut", r"esophag|stomach|pharyn"),
       ("bone", r"stern|rib|vertebr|manubri|xiphoid|clavic|costal")]
fam_of = lambda l: next((f for f, rx in FAM if re.search(rx, l, re.I)), "other")

plates, images, actions = [], {}, {}
ONLY = {int(x) for v in opt("--pages") for x in v.split(",") if x.strip()}   # Alex 11/15: "only the most high-yield 10"
for pg in sorted(decks):
    if ONLY and pg not in ONLY: continue
    inkf = D / "ink" / key(pg)
    tapes = [s for s in (json.loads(inkf.read_text(encoding="utf-8")) if inkf.exists() else []) if s.get("t") == "tape" and s.get("box")]
    if not tapes: continue
    why = {it.get("tape"): it.get("why", "") for it in decks[pg].get("items", [])}
    page = pdf[pg - 1]; R = page.rect
    tb = [pymupdf.Rect(t["box"][0] * R.width, t["box"][1] * R.height, t["box"][2] * R.width, t["box"][3] * R.height) for t in tapes]
    # every embedded figure that holds tapes = its own plate (Claude 11/15, TBL-10: two figures on one AI page; before, only
    # the figure with the most tapes was kept). Each tape belongs to the figure around it that holds the most tapes (= old pick).
    # Alex 11/9: "picture drills should be reserved for actual pictures" -> tapes on the AI slides' own text are dropped.
    imgs = [pymupdf.Rect(i["bbox"]) & R for i in page.get_image_info()]
    imgs = [r for r in imgs if r.width * r.height >= 0.04 * R.width * R.height and min(r.width, r.height) >= 80]
    cnt = [sum(1 for b in tb if r.contains((b.tl + b.br) / 2)) for r in imgs]
    own = {}
    for k, b in enumerate(tb):
        hit = [j for j, r in enumerate(imgs) if r.contains((b.tl + b.br) / 2)]
        if hit: own.setdefault(max(hit, key=lambda j: (cnt[j], imgs[j].width * imgs[j].height)), []).append(k)
    groups = sorted(own.items(), key=lambda kv: (imgs[kv[0]].y0, imgs[kv[0]].x0))
    all_t, all_b = tapes, tb
    for gi, (j, keep) in enumerate(groups):
        best = imgs[j]; tapes = [all_t[k] for k in keep]; tb = [all_b[k] for k in keep]
        clip = pymupdf.Rect(best)
        for b in tb: clip |= b
        clip &= R
        zoom = min(3.0, 1200 / max(1, clip.width))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip, alpha=False)
        key_img = f"p{pg:02d}" + ("" if len(groups) == 1 else "abcdef"[gi])
        images[key_img] = "data:image/jpeg;base64," + base64.b64encode(pix.tobytes("jpg", jpg_quality=82)).decode()
        # plate title: the nearest heading line above the figure, else the slide number
        head = ""
        for blk in sorted(page.get_text("blocks"), key=lambda b: -b[3]):
            if blk[3] <= clip.y0 + 2 and len(blk[4].strip()) > 3:
                head = re.sub(r"\s+", " ", blk[4]).strip(); break
        above = re.sub(r"\s+", " ", page.get_text("text", clip=pymupdf.Rect(0, max(0, clip.y0 - 260), R.width, clip.y0 + 2)))
        cap = re.findall(r"Slide (\d+):\s*([^.]*)", above)   # the AI slides' "🖼️ Slide N: Look at …" caption right above the figure
        if not cap and tapes[0].get("slide"):                  # else that slide's caption anywhere on this or the previous page
            near = " ".join(re.sub(r"\s+", " ", pdf[k].get_text()) for k in (pg - 2, pg - 1) if 0 <= k < len(pdf))
            cap = re.findall(rf"Slide ({tapes[0]['slide']}):\s*([^.]*)", near)
        if cap:
            n, txt = cap[-1]; txt = re.sub(r"^(Look at|Follow|Locate|Identify|Trace|Review|Revisit|Compare|Find|Notice)\s+(the\s+)?", "", txt.strip(), flags=re.I)
            head = f"Slide {n} · {txt[:1].upper() + txt[1:]}"
        head = re.sub(r"^[^\w]+", "", head)
        head = (head[:75].rsplit(" ", 1)[0] + "…") if len(head) > 78 else head
        head = head or f"Slide {tapes[0].get('slide', pg)}"
        boxes = []
        for t, b in zip(tapes, tb):
            l = (t.get("ans") or "").strip()
            if not l: continue
            boxes.append({"x": round((b.x0 - clip.x0) / clip.width * 100, 3), "y": round((b.y0 - clip.y0) / clip.height * 100, 3),
                          "w": round(b.width / clip.width * 100, 3), "h": round(b.height / clip.height * 100, 3), "l": l, "f": fam_of(l)})
            w = re.sub(r"<[^>]+>", "", why.get(t.get("n"), "") or "").strip()
            if w and l not in actions: actions[l] = [w[:160].rstrip() + ("…" if len(w) > 160 else ""), fam_of(l)]
        if boxes: plates.append({"t": f"{head} (p{pg})", "img": key_img, "b": boxes})
if not plates:                                   # no real pictures in this lecture -> no drill: remove its stickies + file
    gone = 0
    for pg in range(1, len(pdf) + 1):
        mf = D / "marks" / key(pg)
        if not mf.exists(): continue
        ms = json.loads(mf.read_text(encoding="utf-8")); keep = [m for m in ms if not (m.get("kind") == "drill" and m.get("file") == out_rel)]
        if len(keep) != len(ms): mf.write_text(json.dumps(keep)); gone += len(ms) - len(keep)
    f = GAMES / out_rel
    if f.exists(): f.replace(f.with_name(f.name + ".no-pictures"))
    sys.exit(f"No real pictures with Label Hunt tapes -> no drill ({gone} sticky removed, file parked as .no-pictures).")

action_plates = {p["t"]: [b["l"] for b in p["b"] if b["l"] in actions] for p in plates}
action_plates = {k: v for k, v in action_plates.items() if v}
apool = {}
for l, (w, f) in actions.items(): apool.setdefault(f, []).append(w)

# ---------- 2. clone the MSK drill with the new data ----------
s = template.read_text(encoding="utf-8")
i = s.find("const IMAGES"); j = s.find("};", i) + 2
s = s[:i] + "const IMAGES = " + json.dumps(images) + ";" + s[j:]
a = s.find("const PLATES"); b = s.find("const NEUROVASC")
b = s.rfind("/*", a, b)                           # keep the comment block before NEUROVASC out of the cut
DATA_JS = ("const PLATES = " + json.dumps(plates, ensure_ascii=False, indent=1) + ";\n"
           "const NERVES = {};\nconst NPOOL = { girdle: [], deep: [] };\nconst ATTACHMENTS = {};\nconst ATTACH_PLATES = {};\n"
           "/* 📖 'what it is' mode reuses the actions engine: label -> [description from the Label Hunt explanation, family] */\n"
           "const ACTIONS = " + json.dumps(actions, ensure_ascii=False, indent=1) + ";\n"
           "const ACTION_PLATES = " + json.dumps(action_plates, ensure_ascii=False, indent=1) + ";\n"
           "const APOOL = " + json.dumps(apool, ensure_ascii=False) + ";\n\n")
s = s[:a] + DATA_JS + s[b:]

def rep(x, y, n=None):
    global s
    c = s.count(x)
    if c == 0 or (n is not None and c != n): sys.exit(f"template changed? '{x[:60]}' found {c}x")
    s = s.replace(x, y)

rep("const NEUROVASC = /\\b(nerve|artery|vein|ramus|rami|plexus)\\b/i;", "const NEUROVASC = /$^/;   /* labels stay readable in the 📖 mode */")
rep("const MODE_ORDER=['muscle','nerve','attachment','action'];", "const MODE_ORDER=['muscle','action'];")
s = re.sub(r"<title>.*?</title>", f"<title>{name} — Picture Drill</title>", s, count=1, flags=re.S)
rep("Drill: <b>muscles</b>", "Drill: <b>names</b>")
rep("MODE==='muscle' ? 'muscles'", "MODE==='muscle' ? 'names'")
rep("(MODE==='attachment' ? 'attachments' : 'actions')", "(MODE==='attachment' ? 'attachments' : 'what it is')")
rep("Cycle muscles → nerves → attachments → actions", "Switch names ↔ what it is")
rep("`All ${it.g.length} ringed muscles share this supplied action \\u2014 what do they do?`",
    "`All ${it.g.length} ringed labels share this description \\u2014 which fits?`")
rep("'What is the action of the ringed muscle?'", "'Which description fits the ringed structure?'")
rep("say('Action: ' + correct + '.')", "say(correct)")
# help card: replace the MSK-specific paragraphs
hs = s.find('<div><b>Drill: muscles</b>'); he = s.find('</div>', hs) + 6
s = s[:hs] + ("<div><b>Drill: names</b> hides the labels and asks you to name each red box. <b>Drill: what it is</b> leaves the labels "
              "readable, rings one and asks which description / clinical note fits it (from your Label Hunt explanations).</div>") + s[he:]
ds = s.find("<h3>Two details the answers round off</h3>")
if ds > 0:
    de = s.find("<h3>", ds + 5); s = s[:ds] + s[de:]
# report the score to the pad like the other games
rep("const total=S.items.length, clean=S.firstTry.filter(Boolean).length;",
    "const total=S.items.length, clean=S.firstTry.filter(Boolean).length;\n"
    "  try{ parent.postMessage({ padGame:'done', title:'🦴 " + name.replace("'", "") + " Picture Drill · ' + (DECK[pi]?DECK[pi].t:''), score: clean, total,"
    " missed:[...new Set(S.missed.map(n=>{ const it=S.items[n]; return ansOf(DECK[it.p],it.g,it.q); }))] }, '*'); }catch(e){}", 1)
s = s.replace(".quiz{margin-top:14px;position:sticky;bottom:0;", ".quiz{margin-top:14px;position:relative;bottom:auto;")   # Alex 11/9: sticky answer panel slid over the picture once the Jarvis bar was added
# Alex 11/9: zoom bar = its own floating, draggable layer (top-right, drag the grip; position remembered)
s = s.replace(".zoombar{position:absolute;right:9px;bottom:9px;z-index:9;", ".zoombar{position:absolute;top:9px;right:9px;z-index:30;touch-action:none;opacity:.92;")
s = s.replace('<button id="zout" aria-label="Zoom out">&minus;</button>', '<span id="zgrip" title="Drag to move" style="cursor:grab;padding:4px 6px;color:#8a95a8;font-size:14px">⠿</span><button id="zout" aria-label="Zoom out">&minus;</button>')
ZB_JS = """
(()=>{ const zb=document.querySelector('.zoombar'), g=document.getElementById('zgrip'), wrap=document.getElementById('stagewrap'); if(!zb||!g||!wrap) return;
  const put=(x,y)=>{ const W=wrap.clientWidth-zb.offsetWidth, H=wrap.clientHeight-zb.offsetHeight; x=Math.max(0,Math.min(W,x)); y=Math.max(0,Math.min(H,y)); zb.style.left=x+'px'; zb.style.top=y+'px'; zb.style.right='auto'; return [x,y]; };
  try{ const sv=JSON.parse(localStorage.getItem('zbpos')||'null'); if(sv) setTimeout(()=>put(sv[0],sv[1]),300); }catch{}
  g.onpointerdown=e=>{ e.preventDefault(); g.setPointerCapture(e.pointerId); const r0=zb.getBoundingClientRect(), w0=wrap.getBoundingClientRect(), dx=e.clientX-r0.left, dy=e.clientY-r0.top; let last;
    g.onpointermove=ev=>{ last=put(ev.clientX-w0.left-dx, ev.clientY-w0.top-dy); };
    g.onpointerup=()=>{ g.onpointermove=null; g.onpointerup=null; if(last) try{ localStorage.setItem('zbpos',JSON.stringify(last)); }catch{} }; };
})();
"""
i = s.rfind("</script>"); s = s[:i] + ZB_JS + s[i:] if i > 0 else s
out = GAMES / out_rel; out.parent.mkdir(parents=True, exist_ok=True); out.write_text(s, encoding="utf-8")
import subprocess as _sp; _sp.run([sys.executable, str(Path(__file__).with_name("drill_progress_patch.py")), str(out)])
_sp.run([sys.executable, str(Path(__file__).with_name("drill_ask_patch.py")), str(out), "--pdf", rel])   # 📤 ask bar, 🔍 recheck, mask shadows (Alex 11/9)   # ✓ progress, 📋 plates, Esc (Alex 11/9)
_sp.run([sys.executable, str(Path(__file__).with_name("drill_compact_patch.py")), str(out)])   # 💬 folded Jarvis bar (Alex 11/9)
for _p in ("drill_recenter_patch.py", "drill_dedupe_patch.py"): _sp.run([sys.executable, str(Path(__file__).with_name(_p)), str(out)])   # 🎯 recenter + no duplicate choices (Alex 11/11)

# ---------- 3. pin 🦴 Picture Drill stickies (replace old ones + any red picgame stickies for this PDF) ----------
for page, x, y in pins:
    mf = D / "marks" / key(page); marks = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
    marks = [m for m in marks if m.get("file") != out_rel and m.get("kind") != "picgame"]
    marks.append({"t": "game", "kind": "drill", "file": out_rel, "label": f"{name} · {len(plates)} pics", "x": x, "y": y, "w": 0.16})
    mf.write_text(json.dumps(marks))
nb = sum(len(p["b"]) for p in plates)
print(f"{len(plates)} pictures · {nb} boxes · {len(actions)} 'what it is' clues -> {out} ({out.stat().st_size // 1024} KB); pinned p{[p[0] for p in pins]}")
