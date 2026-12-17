"""Picture Drill: Escape leaves the game, per-plate ✓ (done at least once) saved, resume last plate, plate list.
Usage: python patch_drill_progress.py <drill.html>   (idempotent-ish: refuses to patch twice)"""
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "DRILL_KEY" in s:
    print("already patched"); sys.exit()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:70]); s = s.replace(a, b)

# 📋 plates button in the header
rep('<button id="help" aria-label="Controls">Controls</button>',
    '<button id="plates" aria-label="All plates">📋 Plates</button><button id="help" aria-label="Controls">Controls</button>')
# CSS for the plate list
rep('</style>\n</head>', '''.platelist{position:fixed;inset:8% 6%;z-index:60;background:#151a22;border:1px solid #3a4456;border-radius:14px;padding:12px;overflow:auto;display:none;box-shadow:0 10px 40px #000a}
.platelist.show{display:block} .platelist h3{margin:0 0 8px;font-size:17px}
.platelist button{display:flex;width:100%;text-align:left;gap:8px;align-items:center;margin:4px 0;padding:9px 10px;font-size:15px}
.platelist .ck{width:22px;text-align:center;font-size:16px} .platelist .cur{outline:2px solid #f2b134}
</style>
</head>''')
rep('<div class="done-card" id="donecard">', '<div class="platelist" id="platelist"></div>\n    <div class="done-card" id="donecard">')
# progress storage + plate list + escape
rep("loadRun(0);", """/* Alex 11/9: ✓ plates finished at least once (saved), resume where he left off, 📋 list, Esc leaves the game */
const DRILL_KEY = 'drill:' + document.title;
let DONE = {}; try { DONE = JSON.parse(localStorage.getItem(DRILL_KEY) || '{}'); } catch {}
const saveDone = () => { try { localStorage.setItem(DRILL_KEY, JSON.stringify(DONE)); } catch {} };
function markPlate(i){ (DONE.plates = DONE.plates || {})[i] = 1; saveDone(); }
function doneCount(){ return Object.keys(DONE.plates || {}).length; }
function platesList(){
  const L = $('platelist'); L.innerHTML = '<h3>📋 Plates · ✓ ' + doneCount() + ' / ' + DECK.length + ' done at least once</h3>';
  DECK.forEach((P, k) => { const b = document.createElement('button'); if (k === pi) b.className = 'cur';
    b.innerHTML = '<span class="ck">' + ((DONE.plates || {})[k] ? '✅' : '⬜') + '</span><span>' + (k + 1) + '. ' + P.t + '</span>';
    b.onclick = () => { L.classList.remove('show'); loadRun(k); }; L.append(b); });
  const c = document.createElement('button'); c.textContent = 'Close'; c.onclick = () => L.classList.remove('show'); L.append(c);
}
$('plates').onclick = () => { const L = $('platelist'); if (L.classList.contains('show')) { L.classList.remove('show'); return; } platesList(); L.classList.add('show'); };
addEventListener('keydown', e => { if (e.key !== 'Escape') return;
  const L = $('platelist'); if (L.classList.contains('show')) { L.classList.remove('show'); return; }
  if ($('helpcard') && $('helpcard').classList.contains('show')) return;
  try { parent.postMessage({ padGame: 'esc' }, '*'); } catch {} }, true);
loadRun(Math.min(DONE.last || 0, DECK.length - 1));""")
# show ✓ in the plate counter + remember the last plate
rep("$('pcount').textContent = `Plate ${p+1} of ${DECK.length}`;",
    "$('pcount').textContent = `Plate ${p+1} of ${DECK.length}` + ((DONE.plates||{})[p] ? ' · ✅ done before' : '') + ` · ✓ ${doneCount()}/${DECK.length}`; DONE.last = p; saveDone();")
# a finished plate (single-plate run) gets its ✓; a whole-deck run checks every plate
rep("function finish(){\n  S.cur=null; drawRail();",
    "function finish(){\n  S.cur=null; drawRail();\n  if (runsWholeDeck()) DECK.forEach((_, k) => markPlate(k)); else markPlate(pi);\n  $('pcount').textContent = `Plate ${pi+1} of ${DECK.length} · ✅ done · ✓ ${doneCount()}/${DECK.length}`;")
open(p, "w", encoding="utf-8").write(s)
print("patched")
