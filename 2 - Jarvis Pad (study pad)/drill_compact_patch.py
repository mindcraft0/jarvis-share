"""Picture Drill (Alex 11/9): the Jarvis bar folds into one small '💬 Ask Jarvis ▾' button (opens below, scroll to it),
and in side-by-side mode the answer column scrolls instead of freezing.  python drill_compact_patch.py <drill.html>"""
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "asktog" in s:
    print("compact: already patched"); sys.exit()
def rep(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:70]); s = s.replace(a, b)
rep("body.sbs .quiz{flex:0 0 336px;margin-top:0;position:sticky;top:14px;bottom:auto;",
    "body.sbs .quiz{flex:0 0 336px;margin-top:0;position:sticky;top:14px;bottom:auto;max-height:calc(100vh - 28px);overflow-y:auto;")
rep('<div class="askbar" id="askbar">',
    '<button class="asktog" id="asktog" type="button">💬 Ask Jarvis · 🔍 Recheck mask ▾</button>\n    <div class="askbar folded" id="askbar">')
rep("</style>", ".asktog{width:100%;margin-top:12px;padding:8px;font-size:14px;opacity:.85;border-style:dashed}\n.askbar.folded{display:none}\n</style>")
i = s.rfind("</script>")
s = s[:i] + """
(()=>{ const t=document.getElementById('asktog'), b=document.getElementById('askbar'); if(!t||!b) return;
  const set=open=>{ b.classList.toggle('folded',!open); t.textContent = open ? '💬 Hide Jarvis bar ▴' : '💬 Ask Jarvis · 🔍 Recheck mask ▾'; try{localStorage.setItem('askbarOpen',open?'1':'');}catch{} if(open) setTimeout(()=>b.scrollIntoView({behavior:'smooth',block:'nearest'}),50); };
  let o=false; try{ o=!!localStorage.getItem('askbarOpen'); }catch{} set(o);
  t.onclick=()=>set(b.classList.contains('folded')); })();
""" + s[i:]
open(p, "w", encoding="utf-8").write(s)
print("compact: patched")
