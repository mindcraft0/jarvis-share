"""📎 Turn a lecture folder's Brightspace extras into text the AI-slide builder reads (Alex 2026-11-03: "use all the resources").
  python resources_to_text.py "<lecture folder>"
Every .docx (practice questions, handouts) -> "<name> practice.txt" (or "handout" if the name doesn't say practice/question).
Pictures inside are saved to build/res_img/ so Claude can make picture quizzes from them. oneshot_openrouter.py picks the .txt up."""
import re, sys, zipfile
from pathlib import Path
lec = Path(sys.argv[1])
for f in lec.glob("*.docx"):
    z = zipfile.ZipFile(f); x = z.read("word/document.xml").decode("utf8")
    paras = [re.sub(r"<[^>]+>", "", p).strip() for p in re.findall(r"<w:p[ >].*?</w:p>", x, flags=re.S)]
    kind = "practice" if re.search(r"practice|question|quiz", f.stem, re.I) else "handout"
    out = lec / f"{f.stem} {kind}.txt"; out.write_text("\n".join(p for p in paras if p), encoding="utf-8")
    imgs = lec / "build" / "res_img"; imgs.mkdir(parents=True, exist_ok=True)
    for n in z.namelist():
        if n.startswith("word/media/"): (imgs / f"{f.stem[:30]}_{Path(n).name}").write_bytes(z.read(n))
    print("📎", out.name)
