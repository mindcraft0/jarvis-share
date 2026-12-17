"""Simple conceptual PICTURE quizzes per chunk (like 'Embryo basics picture quiz (Ch1/Ch2)', Alex 11/6 3:40 AM).
Crops each original lecture slide's figure -> data/media, asks a cheap vision model for baby-simple picture
questions in the same style, writes data/quizzes/<stem>_ch<N>.json and pins it top-right of the chunk's first AI page.
Usage: python make_picture_quizzes.py            (all chunks in CHUNKS)
       python make_picture_quizzes.py 4 5        (only those chunks)"""
import json, re, base64, hashlib, sys, os, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pymupdf, requests

HERE = Path(__file__).parent; M = HERE / "data" / "media"; QZ = HERE / "data" / "quizzes"
LEC = Path(r"C:\Users\YOU\Desktop\OMS semester 1\hdm\CVP (cardio)\week 1\TBL-2 Embryology and congenital defects")
SRC = LEC / "Cardiopulmonary_26_TBL-2_Embryology and Congenital Defects of the Cardiovascular System.pdf"
PAD_PATH = "CVP (cardio)/week 1/TBL-2 Embryology and congenital defects/cvp tbl 2 ai slides (one-shot, dark, with writing space).pdf"
TAG, NAME = "TBL2", "Embryo basics picture quiz"
# chunk -> (AI-slides page where the chunk starts, original lecture slides with its figures, topic)
CHUNKS = {
    3: (12, [13, 14, 15, 16, 17, 18, 19], "septation: sinus venosus, endocardial cushions, atrial septa, foramen ovale, ventricular septum, truncus/conotruncal septum"),
    4: (19, [20, 21, 25, 26, 27], "first heartbeat, when defects arise, shunts, cyanosis, left-to-right vs right-to-left, Eisenmenger"),
    5: (24, [28, 29, 30, 31, 32, 33, 34], "ASD types, PFO, VSD types, AVSD (holes in the walls)"),
    6: (31, [35, 36, 37, 38, 39], "PDA, coarctation of the aorta, aortic stenosis, pulmonic stenosis"),
    7: (40, [42, 43, 44, 45, 46, 48], "cyanotic defects: truncus arteriosus, transposition, tricuspid atresia, tetralogy of Fallot, TAPVR, HLHS"),
    8: (50, [21, 50], "big picture: susceptible stages/timing of defects and the summary map of congenital heart defects"),
}
ENV = Path("D:/Projects/jarvis-avatar/.env")
KEY = next(l.split("=", 1)[1].strip().strip('"') for l in ENV.read_text(encoding="utf-8").splitlines() if l.startswith("OPENROUTER_API_KEY="))
try:                                                       # Alex 11/9: use the AI-providers page key (Credential Manager) first;
    import keyring as _kr; KEY = _kr.get_password("jarvis-pad-ai", "openrouter") or KEY   # the old Riko .env key hit its $30 cap
except Exception: pass
MODEL = os.environ.get("VISION_MODEL", "")   # "" = Alex 11/8 bake-off winners, alternating by chunk (+ Haiku backup)
WINNERS = ["openai/gpt-6.1-sol", "google/gemini-4-argon"]; BACKUP = "anthropic/claude-haiku-5.5"
EXAMPLE = json.loads((QZ / "embryo_basics_picture_quiz_ch2.json").read_text(encoding="utf-8"))["items"][:3]


def crop(doc, n):
    p = doc[n - 1]; A = p.rect.width * p.rect.height; rects = []
    for im in p.get_images(full=True):
        for r in p.get_image_rects(im[0]):
            if 0.03 * A < r.width * r.height < 0.6 * A and r.y0 > p.rect.height * 0.12: rects.append(r)
    if not rects: return None
    u = rects[0]
    for r in rects[1:]: u |= r
    u = pymupdf.Rect(u.x0 - 4, u.y0 - 14, u.x1 + 4, u.y1 + 4) & p.rect
    b = p.get_pixmap(dpi=170, clip=u).tobytes("png")
    name = ("emb_" if TAG == "TBL2" else "pq_") + f"{TAG}_{n}_" + hashlib.md5(b).hexdigest()[:8] + ".png"
    (M / name).write_bytes(b)
    small = p.get_pixmap(dpi=80, clip=u).tobytes("jpeg", jpg_quality=80)   # the model only needs a small copy (big ones failed)
    return name, small, " ".join(p.get_text().split())[:1500]


def build(ch):
    start, slides, topic = CHUNKS[ch]
    doc = pymupdf.open(SRC); content = []; names = []
    for n in slides:
        c = crop(doc, n)
        if not c: continue
        name, b, txt = c; names.append(name)
        content.append({"type": "text", "text": f"IMAGE /media/{name}  (lecture slide {n}). Slide text: {txt}"})
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}})
    prompt = (f"Make a SIMPLE CONCEPTUAL PICTURE QUIZ for chunk {ch} of a first-year DO cardiopulmonary lecture. Topic: {topic}.\n"
              "Alex wants baby-simple questions that make him LOOK at the pictures and get the big idea (not trivia). "
              "Write 10-12 multiple-choice items. Most items must use one of the images: start the q with 🖼️, point to what to look at "
              "(colour, letter, arrow, region you can actually see), and set \"img\" to that image's /media/... path exactly as given. "
              "A few no-picture 'why' items are fine (omit img). 4 choices each, correct answer ALWAYS first (\"a\": 0; the pad shuffles). "
              "\"why\": 1-2 short friendly sentences with <b>bold</b> key words, plus a memory hook when there's a good one. "
              "Only ask about things that are really visible/labelled in the image or stated in the slide text. "
              'Return ONLY JSON: {"items": [...]} . Style example:\n' + json.dumps(EXAMPLE, ensure_ascii=False))
    first = MODEL or WINNERS[ch % 2]
    for model in [first, first, BACKUP]:   # 2 tries on the chunk's model, then the cheap backup
        try:
            r = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=300, headers={"Authorization": f"Bearer {KEY}"},
                json={"model": model, "temperature": 0.3, "max_tokens": int(os.environ.get("MAXTOK", 7000)), "usage": {"include": True},
                      "messages": [{"role": "user", "content": [{"type": "text", "text": prompt}] + content}]})
            j = r.json()
            try:
                import sys as _s; _s.path.insert(0, str(HERE)); import ai_providers
                u = j.get("usage") or {}; ai_providers.log_external("openrouter", "picture-quiz", u.get("total_tokens"), u.get("cost"), ok="choices" in j)
                print(f"  ch{ch}: {model}  ${u.get('cost')}")
            except Exception: pass
            if "choices" not in j: print(ch, str(j)[:300])
            t = j["choices"][0]["message"]["content"]
            items = json.loads(re.search(r"\{.*\}", t, re.S).group(0))["items"]
            ok = [i for i in items if isinstance(i.get("choices"), list) and len(i["choices"]) == 4 and i.get("a") == 0 and i.get("q")
                  and (not i.get("img") or i["img"].removeprefix("/media/") in names)]
            if len(ok) >= 6: break
        except Exception as e:
            print(ch, "retry", e)
    else:
        return ch, 0
    fn = f"{NAME.lower().replace(' ', '_')}_ch{ch}.json"
    (QZ / fn).write_text(json.dumps({"title": f"🧸 {NAME} (Ch{ch})", "items": ok}, ensure_ascii=False, indent=1), encoding="utf-8")
    return ch, len(ok), fn, start


def auto(folder, pdf, prefix, name, only):
    """AUTO mode (Alex 11/6: TBL-6 too): chunks + slides from build/<prefix>.md, start page from the pad's 'Ch N of M' pins."""
    global LEC, SRC, PAD_PATH, TAG, NAME, CHUNKS
    LEC = Path(folder); SRC = LEC / pdf; NAME = name; TAG = re.sub(r"[^A-Za-z0-9]", "", prefix.split(" ", 1)[-1]).upper()
    ai = next(LEC.glob(f"{prefix} ai slides*.pdf"))
    PAD_PATH = "CVP (cardio)/" + ai.resolve().relative_to(Path(r"C:\Users\YOU\Desktop\OMS semester 1\cvp")).as_posix()
    md = (LEC / "build" / f"{prefix}.md").read_text(encoding="utf-8")
    parts = re.split(r"^## 🎉 Chunk (\d+) of \d+:\s*(.*)$", md, flags=re.M)
    aidoc = pymupdf.open(ai); CHUNKS = {}
    for i in range(1, len(parts), 3):
        ch, title, body = int(parts[i]), parts[i + 1].strip(), parts[i + 2]
        slides = list(dict.fromkeys(int(n) for n in re.findall(r"🖼️ Slide (\d+)", body)))
        start = 1
        for pg in range(1, len(aidoc) + 1):
            mf = HERE / "data" / "marks" / (hashlib.md5(f"{PAD_PATH}|{pg}".encode()).hexdigest()[:16] + ".json")
            if mf.exists() and any(m.get("t") == "pin" and m.get("label", "").startswith(f"Ch {ch} of") for m in json.loads(mf.read_text(encoding="utf-8"))):
                start = pg; break
        if slides: CHUNKS[ch] = (start, slides[:8], title + ". Lesson text: " + re.sub(r"\s+", " ", body)[:1500])
    which = [c for c in (only or CHUNKS) if c in CHUNKS]
    with ThreadPoolExecutor(5) as ex:
        res = list(ex.map(build, which))
    for r in res:
        if len(r) == 4:
            subprocess.run([sys.executable, str(HERE / "pad_quiz.py"), str(QZ / r[2]), "--pin-path", PAD_PATH, "--pin-page", str(r[3])])
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__" and sys.argv[1:2] == ["--auto"]:
    a = sys.argv[2:]
    auto(*a[:4], [int(x) for x in a[4:]])
elif __name__ == "__main__":
    which = [int(a) for a in sys.argv[1:]] or list(CHUNKS)
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(build, which))
    print(json.dumps(res, ensure_ascii=False))
