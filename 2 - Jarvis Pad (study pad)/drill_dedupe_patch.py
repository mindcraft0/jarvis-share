"""Picture Drill (Alex 11/11): never show the same answer twice. The engine only skipped EXACT duplicates, so
"Pulmonary artery" and "Pulmonary Artery" (two boxes labelled with different capitals) both showed up as choices.
Now choices are compared case-, space- and punctuation-insensitively.   python drill_dedupe_patch.py <drill.html|template> [...]"""
import shutil
import sys

OLD = "const push = src => { for(const l of src) if(l && l!==correct && !pool.includes(l)) pool.push(l); };"
NEW = ("const _k = s => String(s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();   /* 11/11: case/space-insensitive dedupe */\n"
       "  const _seen = new Set([_k(correct)]);\n"
       "  const push = src => { for(const l of src){ const k=_k(l); if(l && !_seen.has(k)){ _seen.add(k); pool.push(l); } } };")
for p in sys.argv[1:]:
    s = open(p, encoding="utf-8").read()
    if "_seen = new Set([_k(correct)])" in s:
        print("dedupe: already patched", p); continue
    if s.count(OLD) != 1:
        print("dedupe: pattern not found", p); continue
    shutil.copy2(p, p + ".bak-dedupe")
    open(p, "w", encoding="utf-8").write(s.replace(OLD, NEW))
    print("dedupe: patched", p)
