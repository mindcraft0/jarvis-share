"""Picture Drill (Alex 11/11): 🎯 recenter button (GPS-style: pans the zoomed picture back onto the highlighted box, scrolls it
into view and pulses it), and moving to the next question only pans the PICTURE, never the whole page (the page jump made
him lose the answer buttons).   python drill_recenter_patch.py <drill.html> [...]"""
import shutil
import sys

for p in sys.argv[1:]:
    s = open(p, encoding="utf-8").read()
    if 'id="zctr"' in s:
        print("recenter: already patched", p); continue
    def rep(a, b):
        global s
        assert s.count(a) == 1, (s.count(a), a[:70]); s = s.replace(a, b)
    shutil.copy2(p, p + ".bak-recenter")
    rep("function bringIntoView(el){", "function bringIntoView(el, pageToo){")
    rep("  if(r.top >= top && r.bottom <= bot) return;", "  if(!pageToo || (r.top >= top && r.bottom <= bot)) return;   // 11/11: only the 🎯 button may scroll the page")
    rep('<button id="zfit" aria-label="Fit to screen">Fit</button>',
        '<button id="zfit" aria-label="Fit to screen">Fit</button>\n      <button id="zctr" aria-label="Recenter on the highlighted box" title="🎯 Recenter on the highlighted box">🎯</button>')
    rep("</style>", "@keyframes ctrping{0%{box-shadow:0 0 0 0 #ffd166ee}100%{box-shadow:0 0 0 18px #ffd16600}}\n.ctrping{animation:ctrping .7s ease-out 2}\n</style>")
    i = s.rfind("</script>")
    s = s[:i] + """
(()=>{ const b=document.getElementById('zctr'); if(!b) return;
  b.onclick=()=>{ try{ const m=(S&&S.masks)?S.masks.find(x=>x.classList.contains('cur')):null; if(!m) return;
    bringIntoView(m,true); m.classList.remove('ctrping'); void m.offsetWidth; m.classList.add('ctrping'); setTimeout(()=>m.classList.remove('ctrping'),1500); }catch(e){} }; })();
""" + s[i:]
    open(p, "w", encoding="utf-8").write(s)
    print("recenter: patched", p)
