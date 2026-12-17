"""🦴 Picture Drill extras (Alex 11/9): the quiz-style "talk to Jarvis" bar at the bottom of a drill, a 🔍 Recheck-this-mask
button, and answered masks leave a faint shadow (like Label Hunts) instead of vanishing.

  python drill_ask_patch.py <drill.html> --pdf "<pad pdf path>"      (idempotent: skips if already patched)

Bar = 📝 typed question + 📤 Send, 👶 Explain this, 🔊 Read it, 🔍 Recheck this mask. Everything goes to the pad server's
/api/quiz_ask (same as the quizzes, same origin from the pad iframe) with the plate, question, choices, his pick, the expected
label, the box coords and a PNG of the plate with that box outlined (img). recheck:true makes a "pad-drill-recheck" event."""
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
if not args: sys.exit(__doc__)
p = Path(args[0]); pdf = args[args.index("--pdf") + 1] if "--pdf" in args else ""
s = p.read_text(encoding="utf-8")
if "/*ASKBAR*/" in s:
    print("already has the ask bar:", p.name); sys.exit(0)
shutil.copy(p, str(p) + ".bak-ask")

def rep(a, b, n=1):
    global s
    c = s.count(a)
    if c != n: sys.exit(f"anchor not found {c}x: {a[:70]}")
    s = s.replace(a, b)

# 1) answered masks leave a shadow (dashed outline, faint fill) instead of vanishing
rep(".mask.gone{opacity:0;pointer-events:none}",
    ".mask.gone{background:rgba(242,177,52,.30)!important;outline:2px dashed #b8741a!important;color:transparent!important;"
    "animation:none!important;pointer-events:none}   /*ASKBAR shadow (Alex 11/9: like Label Hunts)*/")
# labels with a description stay READABLE (ringed) in the 📖 'what it is' mode
s = s.replace("function kindOf(l){ return NERVES[l] ? 'm'", "function kindOf(l){ return (NERVES[l] || (typeof ACTIONS!=='undefined' && ACTIONS[l])) ? 'm'", 1)

# 2) the bar (under Don't know)
BAR_HTML = """
    <div class="askbar" id="askbar">  <!--ASKBAR-->
      <textarea id="askta" rows="2" placeholder="Type a question for Jarvis (sent only with 📤) · tap 🎤 on the keyboard to talk"></textarea>
      <div class="askrow">
        <button id="asksend" type="button" disabled>📤 Send typed note</button>
        <button id="askexp" type="button">👶 Explain this</button>
        <button id="askspk" type="button">🔊 Read it</button>
        <button id="askchk" type="button" title="Tell Jarvis this mask or its answer looks wrong">🔍 Recheck this mask</button>
      </div>
      <div class="askmsg" id="askmsg"></div>
    </div>"""
rep('<button class="dunno" id="dunno" type="button">Don&rsquo;t know &mdash; show me, then ask again</button>',
    '<button class="dunno" id="dunno" type="button">Don&rsquo;t know &mdash; show me, then ask again</button>' + BAR_HTML)
BAR_CSS = """
/*ASKBAR*/
.askbar{display:flex;flex-direction:column;gap:7px;margin-top:16px;padding-top:12px;border-top:1px dashed rgba(237,230,216,.25)}
.askbar textarea{width:100%;box-sizing:border-box;font:15px/1.35 ui-sans-serif,-apple-system,sans-serif;border-radius:10px;border:1px solid rgba(237,230,216,.25);
  background:rgba(0,0,0,.25);color:inherit;padding:8px;resize:vertical}
.askrow{display:flex;gap:8px;flex-wrap:wrap}
.askrow button{flex:1 1 auto;min-width:120px;padding:9px 10px;border-radius:10px;border:1px solid rgba(237,230,216,.25);background:rgba(255,255,255,.06);
  color:inherit;font:600 14px ui-sans-serif,-apple-system,sans-serif;cursor:pointer}
.askrow button:disabled{opacity:.45;cursor:default}
#askchk{border-color:rgba(224,163,46,.6)}
.askmsg{font-size:13px;opacity:.8;min-height:1em}
"""
i = s.find("</style>"); s = s[:i] + BAR_CSS + s[i:]

# 3) remember his pick + the asked item
rep("function pick(btn,label,n){\n", "function pick(btn,label,n){\n  ASKPICK = label;   /*ASKBAR*/\n")
rep("  const n = S.queue[0]; S.cur = n; const it = S.items[n];\n",
    "  const n = S.queue[0]; S.cur = n; const it = S.items[n];\n  if (ASKN !== n) { ASKN = n; ASKPICK = null; }   /*ASKBAR*/\n")

JS = r"""
/* ===== ASKBAR: talk to Jarvis from the drill (Alex 11/9), same /api/quiz_ask as the pad quizzes ===== */
const PDF_PATH = __PDF__;
var ASKN = null, ASKPICK = null;   /* var: ask() runs during init, before this line */
function askItem(){ const n = (S && S.cur != null) ? S.cur : ASKN; return (S && n != null && S.items[n]) ? { n, it: S.items[n] } : null; }
function askCrop(P, it){            /* the plate with the asked box(es) outlined, as a PNG data URL (<= 1000 px wide) */
  try {
    const im = document.getElementById('plate'); if(!im || !im.naturalWidth) return null;
    const W = Math.min(1000, im.naturalWidth), H = Math.round(W * im.naturalHeight / im.naturalWidth);
    const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d');
    g.drawImage(im, 0, 0, W, H);
    if (it) for (const k of it.g) { const b = P.b[k];
      g.lineWidth = 5; g.strokeStyle = '#ff1744'; g.strokeRect(b.x/100*W - 6, b.y/100*H - 6, b.w/100*W + 12, b.h/100*H + 12);
      g.fillStyle = '#ff1744'; g.font = 'bold 22px sans-serif'; g.fillText('?', b.x/100*W + b.w/100*W + 10, b.y/100*H + 18); }
    return c.toDataURL('image/png');
  } catch(e){ return null; }
}
function askCtx(extra){
  const a = askItem(), P = a ? DECK[a.it.p] : DECK[pi], it = a ? a.it : null;
  const correct = it ? ansOf(P, it.g, it.q) : '';
  const b = it ? P.b[it.g[0]] : null, pm = P && P.t.match(/\(p(\d+)\)\s*$/);
  const opts = [...document.querySelectorAll('#opts button')].map(x => (x.lastChild && x.lastChild.textContent) || x.textContent);
  return Object.assign({
    title: document.title.replace(/\s*—\s*Picture Drill$/, '') + ' 🦴 Picture Drill · ' + (P ? P.t : ''),
    q: (lastPrompt || 'Which label belongs in the highlighted box?') + (b ? ` [box ${it.g[0] + 1} of ${P.b.length} on this plate · drill mode: ${MODE === 'muscle' ? 'names' : 'what it is'}]` : ''),
    choices: opts, picked: ASKPICK || '(not answered yet)', correct,
    why: (b && typeof ACTIONS !== 'undefined' && ACTIONS[b.l]) ? ACTIONS[b.l][0] : '',
    path: PDF_PATH, page: pm ? +pm[1] : null, plate: P ? P.t : '', mode: MODE,
    box: b ? { n: it.g[0] + 1, x: b.x, y: b.y, w: b.w, h: b.h, label: b.l } : null,
    game: decodeURIComponent(location.pathname), img: askCrop(P, it)
  }, extra || {});
}
async function askSend(extra, btn, label){
  const msg = $('askmsg'); if (btn) { btn.disabled = true; btn.textContent = '⏳ Sending…'; }
  try {
    const r = await fetch('/api/quiz_ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(askCtx(extra)) });
    if (!r.ok) throw 0;
    if (btn) btn.textContent = '✅ Sent'; msg.textContent = extra.recheck ? '🔍 Sent: Jarvis will check this mask.' : '📤 Sent to Jarvis.';
    return true;
  } catch(e){ if (btn) btn.textContent = label + ' (retry)'; msg.textContent = 'Could not reach the pad server.'; return false; }
  finally { if (btn) setTimeout(() => { btn.disabled = btn.id === 'asksend' ? !$('askta').value.trim() : false; btn.textContent = label; }, 1600); }
}
(function(){
  const ta = $('askta'), sj = $('asksend');
  ['keydown','keyup','keypress'].forEach(t => ta.addEventListener(t, e => e.stopPropagation()));   /* typing never answers / switches modes */
  ta.addEventListener('input', () => { sj.disabled = !ta.value.trim(); });
  ta.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); sj.click(); } });
  sj.onclick = async () => { if (!ta.value.trim()) return; if (await askSend({ note: ta.value }, sj, '📤 Send typed note')) ta.value = ''; };
  $('askexp').onclick = () => askSend({ explain: true }, $('askexp'), '👶 Explain this');
  $('askchk').onclick = () => askSend({ recheck: true, note: ta.value.trim() }, $('askchk'), '🔍 Recheck this mask');
  let au = null;
  $('askspk').onclick = () => {        /* Alex's Piper voice via the pad (/api/tts), played on this device */
    const opts = [...document.querySelectorAll('#opts button')].map((x, i) => (i + 1) + ': ' + ((x.lastChild && x.lastChild.textContent) || x.textContent));
    const t = ((lastPrompt || '') + ' ' + opts.join('. ')).replace(/[\u{1F300}-\u{1FAFF}☀-➿️]/gu, '').trim();
    try { if (au) { au.pause(); au = null; return; } au = new Audio('/api/tts?t=' + encodeURIComponent(t.slice(0, 600))); au.onended = () => { au = null; }; au.play().catch(() => { au = null; }); } catch(e){}
  };
})();
"""
import json as _json
i = s.rfind("</script>"); s = s[:i] + JS.replace("__PDF__", _json.dumps(pdf)) + s[i:]
p.write_text(s, encoding="utf-8"); print("ask bar + recheck + shadows added:", p.name)
