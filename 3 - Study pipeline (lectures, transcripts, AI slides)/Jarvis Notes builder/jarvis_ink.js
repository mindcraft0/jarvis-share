/* 🖊️ Jarvis Ink: draw on top of any live/animated page (Alex 12/4).
   Include with <script src="jarvis_ink.js"></script> (path relative to the page).
   - Toolbar bottom-right: ✏️ on/off · pen colours · 🖍 highlighter · 🧽 eraser · ↶ undo · 🗑 clear.
   - Apple Pencil / Huion / mouse draw while ink is ON; a finger still scrolls (touch never draws).
   - Strokes are stored in page coordinates (relative to page width), so they stay on the spot while you scroll.
   - Saved in localStorage per page, and mirrored to the Jarvis Pad server when it is reachable. */
(function () {
  const KEY = "jink:" + location.pathname;
  const COLORS = ["#ff5252", "#4fc3f7", "#ffd54f", "#69f0ae", "#ffffff"];
  let strokes = []; try { strokes = JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) {}
  let on = false, tool = "pen", color = COLORS[0], hlColor = "#ffeb3b", cur = null, ext = "";

  const cv = document.createElement("canvas");
  Object.assign(cv.style, { position: "fixed", left: 0, top: 0, zIndex: 9998, pointerEvents: "none", touchAction: "auto" });
  document.body.appendChild(cv);
  const ctx = cv.getContext("2d");
  const W = () => document.documentElement.clientWidth;
  function size() {
    const dpr = window.devicePixelRatio || 1, w = W(), h = window.innerHeight;   // screen-sized canvas (iOS caps huge canvases); strokes are drawn shifted by the scroll
    cv.width = w * dpr; cv.height = h * dpr; cv.style.width = w + "px"; cv.style.height = h + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); draw();
  }
  function line(s) {
    const w = W(); if (!s.p.length) return;
    ctx.save();
    if (s.t === "hl") { ctx.globalAlpha = 0.35; ctx.lineWidth = 18 * w / 1000; }
    else { ctx.globalAlpha = 1; ctx.lineWidth = 2.6 * w / 1000 + 1; }
    const oy = window.scrollY, ox = window.scrollX, top = oy / w, bot = (oy + window.innerHeight) / w;
    if (!s.p.some(q => q[1] > top - 0.05 && q[1] < bot + 0.05)) { ctx.restore(); return; }   // off screen
    ctx.strokeStyle = s.c; ctx.lineCap = ctx.lineJoin = "round"; ctx.beginPath();
    ctx.moveTo(s.p[0][0] * w - ox, s.p[0][1] * w - oy);
    for (const [x, y] of s.p) ctx.lineTo(x * w - ox, y * w - oy);
    if (s.p.length === 1) ctx.lineTo(s.p[0][0] * w + 0.1 - ox, s.p[0][1] * w - oy);
    ctx.stroke(); ctx.restore();
  }
  function draw() { ctx.clearRect(0, 0, cv.width, cv.height); strokes.forEach(line); }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(strokes)); } catch (e) {}
    try { fetch("/api/jink", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ page: location.pathname, strokes }) }).catch(() => {}); } catch (e) {}
  }
  // pull the server copy (so iPad and PC share ink) if it has more strokes than this browser
  try { fetch("/api/jink?page=" + encodeURIComponent(location.pathname)).then(r => r.ok ? r.json() : null).then(d => { if (d && Array.isArray(d.strokes) && d.strokes.length > strokes.length) { strokes = d.strokes; draw(); } }).catch(() => {}); } catch (e) {}

  const pt = e => { const w = W(); return [(e.clientX + window.scrollX) / w, (e.clientY + window.scrollY) / w]; };
  function hitErase(p) {
    const r = 0.012; const before = strokes.length;
    strokes = strokes.filter(s => !s.p.some(q => Math.hypot(q[0] - p[0], q[1] - p[1]) < r));
    if (strokes.length !== before) { draw(); save(); }
  }
  // 👆 Tap-through (Alex 12/4: "still press the HTML buttons but keep drawing"): a quick tap on a link/button/tab presses it;
  // a real stroke (moves > 6px) draws, even if it starts on a button. Finger taps reach buttons too; fingers still scroll.
  const CLICKABLE = 'a,button,input,select,textarea,summary,label,[onclick],[role="button"],[data-k],[tabindex]';
  function under(e) { const pe = cv.style.pointerEvents; cv.style.pointerEvents = "none"; const el = document.elementFromPoint(e.clientX, e.clientY); cv.style.pointerEvents = pe; return el; }
  let down = null;
  function startStroke(p0) {
    if (tool === "erase") { hitErase(p0); cur = { erase: true }; return; }
    cur = { t: tool === "hl" ? "hl" : "pen", c: tool === "hl" ? hlColor : color, p: [p0] }; strokes.push(cur); line(cur);
  }
  cv.addEventListener("pointerdown", e => {
    if (!on) return;
    const el = under(e), hit = el && el.closest ? el.closest(CLICKABLE) : null;
    down = { x: e.clientX, y: e.clientY, p: pt(e), hit, touch: e.pointerType === "touch", el };
    if (down.touch) return;                                    // fingers scroll; a finger TAP is handled on pointerup
    e.preventDefault(); try { cv.setPointerCapture(e.pointerId); } catch (x) {}
    if (hit) return;                                           // wait: tap = press the button, drag = draw
    startStroke(down.p);
  });
  cv.addEventListener("pointermove", e => {
    if (down && !cur && !down.touch && down.hit && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6) startStroke(down.p);
    if (!cur) return; e.preventDefault();
    if (cur.erase) { hitErase(pt(e)); return; }
    cur.p.push(pt(e)); draw();
  });
  const end = e => {
    if (down && !cur && e && e.type === "pointerup" && Math.hypot(e.clientX - down.x, e.clientY - down.y) <= 6) {
      const t = down.hit || (down.touch ? null : null);
      if (t) { try { t.focus && t.focus(); } catch (x) {} t.click(); }
    }
    if (cur && !cur.erase) save(); cur = null; down = null;
  };
  cv.addEventListener("pointerup", end); cv.addEventListener("pointercancel", end);

  // toolbar
  const bar = document.createElement("div");
  bar.innerHTML = `<style>
   #jinkbar{position:fixed;right:12px;bottom:12px;z-index:9999;display:flex;gap:6px;align-items:center;background:#1c202aee;border:1px solid #454b58;border-radius:999px;padding:6px 8px;font:15px 'Segoe UI',system-ui,sans-serif;box-shadow:0 4px 16px #0008}
   #jinkbar button{border:0;background:#3a3e4a;color:#fff;border-radius:999px;min-width:38px;height:38px;font-size:18px;cursor:pointer}
   #jinkbar button.on{outline:3px solid #ffcc00}
   #jinkbar .sw{width:28px;min-width:28px;height:28px;border:2px solid #fff3}
   #jinkbar .tools{display:none;gap:6px;align-items:center}
   #jinkbar.open .tools{display:flex}
  </style><div class="tools">${COLORS.map(c => `<button class="sw" data-c="${c}" style="background:${c}"></button>`).join("")}
   <button data-t="hl" title="Highlighter">🖍</button><button data-t="erase" title="Eraser">🧽</button>
   <button data-a="undo" title="Undo">↶</button><button data-a="clear" title="Clear page">🗑</button></div>
   <button data-a="toggle" title="Draw on this page">✏️</button>`;
  bar.id = "jinkbar"; document.body.appendChild(bar);
  if (window.parent !== window) bar.style.display = "none";   // on the Jarvis Pad the top toolbar drives the ink (Alex 12/4: no extra pen button)
  const paint = () => {
    bar.classList.toggle("open", on); cv.style.pointerEvents = on ? "auto" : "none";
    bar.querySelector('[data-a="toggle"]').classList.toggle("on", on);
    bar.querySelectorAll("[data-c]").forEach(b => b.classList.toggle("on", tool === "pen" && b.dataset.c === color));
    bar.querySelectorAll("[data-t]").forEach(b => b.classList.toggle("on", tool === b.dataset.t));
  };
  bar.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.a === "toggle") on = !on;
    else if (b.dataset.c) { tool = "pen"; color = b.dataset.c; }
    else if (b.dataset.t) tool = tool === b.dataset.t ? "pen" : b.dataset.t;
    else if (b.dataset.a === "undo") { strokes.pop(); draw(); save(); }
    else if (b.dataset.a === "clear") { if (confirm("Clear all ink on this page?")) { strokes = []; draw(); save(); } }
    paint();
  });
  // a pen touching the page switches ink on by itself (Apple Pencil / Huion), like GoodNotes
  document.addEventListener("pointerdown", e => { if (!on && e.pointerType === "pen") { on = true; paint(); } }, true);
  let lastY = -1, lastX = -1; window.addEventListener("scroll", () => { lastY = window.scrollY; lastX = window.scrollX; draw(); }, { passive: true });   // ink rides with the page
  setInterval(() => { if (window.scrollY !== lastY || window.scrollX !== lastX) { lastY = window.scrollY; lastX = window.scrollX; draw(); } }, 80);   // backup for browsers that batch scroll events (iOS momentum)
  window.addEventListener("resize", size); window.addEventListener("load", size);
  // 📍 remember the scroll spot so a reload lands where you were (Alex 12/4)
  const SK = "jscroll:" + location.pathname; let sT = 0;
  window.addEventListener("scroll", () => { clearTimeout(sT); sT = setTimeout(() => { try { localStorage.setItem(SK, String(Math.round(window.scrollY / W() * 1e4) / 1e4)); } catch (e) {} }, 300); }, { passive: true });
  window.addEventListener("load", () => { if (location.hash) return; try { const r = parseFloat(localStorage.getItem(SK) || "0"); if (r > 0) setTimeout(() => window.scrollTo(0, r * W()), 50); } catch (e) {} });
  new ResizeObserver(size).observe(document.body);
  size(); paint();
  // 🎛️ Jarvis Pad bridge (Alex 12/4): the pad's own top toolbar drives this ink when the live page is open on the pad.
  // pen/hl/erase -> draw with that colour; any other pad tool (move, hand, select, laser, text…) -> ink off so it scrolls.
  function setExt(t, c) {
    const k = t + "|" + c; if (k === ext) return; ext = k;
    if (t === "pen") { on = true; tool = "pen"; if (c) color = c; }
    else if (t === "hl") { on = true; tool = "hl"; if (c) hlColor = c; }
    else if (t === "erase") { on = true; tool = "erase"; }
    else on = false;
    paint();
  }
  window.__jink = { get: () => strokes, set: s => { strokes = s; draw(); }, setTool: setExt,
    undo: () => { strokes.pop(); draw(); save(); } };
})();
