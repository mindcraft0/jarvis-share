/* 🌱 Seed Garden (Alex 11/30: "a seed, and as I do quiz questions it slowly grows into a beautiful flower").
   Every answered quiz question = growth (right = 1, wrong/guess = 0.5). FULL points = full bloom; the bloomed flower moves to
   the garden shelf and a new (different) seed is planted. Shared by the pad quiz panel and the PHASE Hub (same localStorage).
   API: seedGrow(points) · seedGarden.open() · seedGarden.state() · seedGarden._set(pts) (test hook)                        */
(function () {
  if (window.seedGarden) return;
  const KEY = 'seedGarden.v1', FULL = 120;
  const PALETTES = [
    { a: '#ff8fb1', b: '#ff4f86', c: '#ffd166', name: 'pink rose-petal bloom' },
    { a: '#c3a6ff', b: '#7c4dff', c: '#ffe082', name: 'violet star bloom' },
    { a: '#ffcf8a', b: '#ff8a3d', c: '#7a3e00', name: 'sunset bloom' },
    { a: '#9fe3ff', b: '#3aa7ff', c: '#fff3b0', name: 'sky bloom' },
    { a: '#ffffff', b: '#ffb3d1', c: '#ffd54f', name: 'snow-blush bloom' },
    { a: '#ff9b9b', b: '#e53935', c: '#212121', name: 'poppy' }];
  const load = () => { try { const s = JSON.parse(localStorage.getItem(KEY) || 'null'); if (s && typeof s.pts === 'number') return s; } catch (e) {} return null; };
  const fresh = (bloomed, garden) => ({ pts: 0, bloomed: bloomed || 0, garden: garden || [], seed: Math.floor(Math.random() * 1e9) });
  let S = load() || fresh();
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} };
  const rng = seed => () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
  const look = seed => { const r = rng(seed); return { pal: PALETTES[Math.floor(r() * PALETTES.length)], petals: 5 + Math.floor(r() * 4), lean: (r() - 0.5) * 10, leafSide: r() < 0.5 ? -1 : 1 }; };
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const seg = (f, a, b) => clamp((f - a) / (b - a), 0, 1);

  /* ---------- drawing (viewBox 0 0 100 150) ---------- */
  function svg(pts, seed, big) {
    const f = clamp(pts / FULL, 0, 1), L = look(seed), P = L.pal, id = 'sg' + seed % 100000 + (big ? 'b' : 's');
    const soilY = 112, crack = seg(f, 0.02, 0.08), stemF = seg(f, 0.06, 0.55), budF = seg(f, 0.48, 0.7), openF = seg(f, 0.7, 1);
    const topY = soilY - (4 + 66 * stemF), topX = 50 + L.lean * stemF;
    let g = '';
    // pot + soil
    g += `<path d="M24 112 L76 112 L70 146 L30 146 Z" fill="url(#${id}pot)"/><rect x="21" y="106" width="58" height="9" rx="3" fill="#b5653a"/>`;
    g += `<ellipse cx="50" cy="111" rx="26" ry="4" fill="#4a2c1a"/>`;
    // the seed (shrinks into the soil as the sprout takes over)
    if (f < 0.2) { const sv = 1 - seg(f, 0.08, 0.2); g += `<g opacity="${sv}"><ellipse cx="50" cy="109" rx="${5 * (0.6 + 0.4 * sv)}" ry="3.4" fill="#8d5a2b"/>` + (crack > 0 ? `<path d="M47 108 l2 1.5 l2 -2 l2 1.5" stroke="#f3d9a4" stroke-width="${0.8 * crack}" fill="none"/>` : '') + `</g>`; }
    if (stemF > 0) {
      const cx = 50 + L.lean * 0.3 * stemF, cy = soilY - (4 + 66 * stemF) * 0.55;
      g += `<path d="M50 ${soilY} Q ${cx} ${cy} ${topX} ${topY}" stroke="#3f9b4f" stroke-width="${1.6 + 1.6 * stemF}" fill="none" stroke-linecap="round"/>`;
      // leaves: 2 baby leaves first, then 2 grown-up leaves
      const leaf = (t, side, size, k) => { if (k <= 0) return ''; const x = 50 + (topX - 50) * t, y = soilY - (soilY - topY) * t, s = size * k;
        return `<path d="M${x} ${y} q ${side * s * 0.6} ${-s * 0.9} ${side * s} ${-s * 0.2} q ${-side * s * 0.4} ${s * 0.6} ${-side * s} ${s * 0.2} Z" fill="#5cc46a" stroke="#2f7d3c" stroke-width="0.6"/>`; };
      g += leaf(0.55, -1, 9, seg(f, 0.1, 0.2) * (1 - seg(f, 0.5, 0.65) * 0.3)) + leaf(0.55, 1, 9, seg(f, 0.12, 0.22) * (1 - seg(f, 0.5, 0.65) * 0.3));
      g += leaf(0.3, L.leafSide, 15, seg(f, 0.28, 0.42)) + leaf(0.62, -L.leafSide, 13, seg(f, 0.38, 0.52));
    }
    if (budF > 0) {
      const n = L.petals, R = 7 + 17 * openF;
      if (openF > 0) {   // petals open around the center: an outer ring + a smaller inner ring, teardrop-shaped with a soft vein
        const petal = (ang, len, wid, fill, op) => `<g transform="rotate(${ang} ${topX} ${topY})" opacity="${op}"><path d="M${topX} ${topY} C ${topX - wid} ${topY - len * 0.35}, ${topX - wid * 0.8} ${topY - len * 0.95}, ${topX} ${topY - len} C ${topX + wid * 0.8} ${topY - len * 0.95}, ${topX + wid} ${topY - len * 0.35}, ${topX} ${topY} Z" fill="${fill}" stroke="${P.b}" stroke-width="0.45"/>` +
          `<path d="M${topX} ${topY - len * 0.15} L ${topX} ${topY - len * 0.8}" stroke="#ffffff55" stroke-width="0.5"/></g>`;
        for (let k = 0; k < n; k++) g += petal(k * 360 / n + 10 * (1 - openF), R, 2.5 + 5.5 * openF, `url(#${id}pet)`, 0.55 + 0.45 * openF);
        const inner = seg(openF, 0.35, 1);
        if (inner > 0) for (let k = 0; k < n; k++) g += petal(k * 360 / n + 180 / n, R * 0.62 * inner, 2 + 3.5 * inner, P.a, 0.9);
        g += `<circle cx="${topX}" cy="${topY}" r="${2.5 + 3.5 * openF}" fill="${P.c}" stroke="#00000022" stroke-width="0.5"/>`;
        for (let k = 0; k < 9; k++) { const a = k * 40 * Math.PI / 180, rr = (k % 2 ? 1.4 : 2.6) * openF; g += `<circle cx="${topX + Math.cos(a) * rr}" cy="${topY + Math.sin(a) * rr}" r="0.55" fill="#00000040"/>`; }
      } else {             // the bud swells: green cup + a peek of petal color
        g += `<ellipse cx="${topX}" cy="${topY - 4 * budF}" rx="${2.5 + 2.5 * budF}" ry="${3 + 4 * budF}" fill="${P.b}" opacity="${0.4 + 0.6 * budF}"/>`;
        g += `<path d="M${topX - 4 * budF - 1} ${topY - 1} Q ${topX} ${topY + 3} ${topX + 4 * budF + 1} ${topY - 1} L ${topX} ${topY - 6 * budF} Z" fill="#3f9b4f"/>`;
      }
    }
    if (f >= 1) { g += `<g class="sg-spark">` + [[-22, -8], [20, -14], [-14, -24], [16, 4], [0, -30]].map(([dx, dy], k) => `<text x="${topX + dx}" y="${topY + dy}" font-size="6" style="animation-delay:${k * 0.35}s">✨</text>`).join('') + `</g>`; }
    return `<svg viewBox="0 0 100 150" width="100%" height="100%" aria-label="Seed garden: ${Math.round(f * 100)}% grown">
      <defs><linearGradient id="${id}pot" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#d9824f"/><stop offset="1" stop-color="#9c4f28"/></linearGradient>
      <radialGradient id="${id}pet" cx="0.5" cy="0.8" r="0.9"><stop offset="0" stop-color="${P.a}"/><stop offset="1" stop-color="${P.b}"/></radialGradient></defs>${g}</svg>`;
  }
  const stageName = f => f >= 1 ? 'in full bloom 🌸' : f >= 0.7 ? 'opening up' : f >= 0.48 ? 'a bud is forming' : f >= 0.28 ? 'growing leaves' : f >= 0.08 ? 'a little sprout' : f > 0.02 ? 'the seed is cracking' : 'a seed in the soil';

  /* ---------- the little pot on the page ---------- */
  const css = document.createElement('style');
  css.textContent = `#seedPot{position:fixed;left:2px;bottom:46px;width:54px;height:80px;/* in the dock column, just above the ⚙️ (Alex 12/4) */ z-index:30;cursor:pointer;filter:drop-shadow(0 4px 8px #0008);transition:transform .2s}
  #seedPot:hover{transform:scale(1.06)} #seedPot.grew{animation:sgPop .6s} @keyframes sgPop{40%{transform:scale(1.18) translateY(-4px)}}
  #seedPot .sgx{position:absolute;top:-8px;right:-8px;width:20px;height:20px;border-radius:50%;border:0;background:#0009;color:#fff;font-size:11px;display:none}
  #seedPot:hover .sgx{display:block}
  #seedBig{position:fixed;inset:0;z-index:60;background:#000b;display:flex;align-items:center;justify-content:center}
  #seedBig .card{background:#1c1f26;color:#eee;border-radius:20px;padding:18px 22px;width:min(380px,92vw);text-align:center;font:15px system-ui;box-shadow:0 20px 60px #000}
  #seedBig .pic{height:300px} #seedBig .bar{height:10px;background:#333;border-radius:9px;overflow:hidden;margin:10px 0 6px} #seedBig .bar i{display:block;height:100%;background:linear-gradient(90deg,#5cc46a,#ff8fb1)}
  #seedBig .shelf{display:flex;gap:4px;justify-content:center;flex-wrap:wrap;margin-top:10px} #seedBig .shelf div{width:34px;height:50px}
  #seedBig button{margin-top:10px;border:0;border-radius:10px;padding:8px 16px;background:#3a3f4b;color:#fff;font-size:15px}
  .sg-spark text{animation:sgTw 1.6s infinite} @keyframes sgTw{50%{opacity:.2}}`;
  document.head.append(css);
  let pot = null;
  function paint(grew) {
    if (pot === null) { try { if (localStorage.getItem('seedGarden.hidden') === '1') return; } catch (e) {} }
    if (!pot) { pot = document.createElement('div'); pot.id = 'seedPot'; pot.title = 'Your seed: answer quiz questions to grow it';
      document.body.append(pot); pot.onclick = e => { if (e.target.closest('.sgx')) { e.stopPropagation(); pot.remove(); pot = false; try { localStorage.setItem('seedGarden.hidden', '1'); } catch (e2) {} return; } open(); }; }
    if (!pot) return;
    pot.innerHTML = svg(S.pts, S.seed, false) + '<button class="sgx" title="hide the pot (seedGarden.show() brings it back)">✕</button>';
    if (grew) { pot.classList.remove('grew'); void pot.offsetWidth; pot.classList.add('grew'); }
  }
  function open() {
    const f = clamp(S.pts / FULL, 0, 1), left = Math.max(0, Math.ceil((FULL - S.pts) / 1));
    const b = document.createElement('div'); b.id = 'seedBig';
    b.innerHTML = `<div class="card"><div class="pic">${svg(S.pts, S.seed, true)}</div><b>${f >= 1 ? 'It bloomed! 🌸' : 'Your plant: ' + stageName(f)}</b>
      <div class="bar"><i style="width:${Math.round(f * 100)}%"></i></div><div style="opacity:.8;font-size:13px">${f >= 1 ? 'The next question plants a new seed. This one goes on your shelf.' : `About ${left} more right answers to full bloom (a miss still grows it a little)`}</div>
      ${S.garden.length ? `<div style="margin-top:10px;opacity:.8;font-size:13px">🌼 Your garden: ${S.garden.length} flower${S.garden.length > 1 ? 's' : ''}</div><div class="shelf">${S.garden.slice(-12).map(sd => `<div>${svg(FULL, sd, false)}</div>`).join('')}</div>` : ''}
      <button class="sgwalk" style="margin-right:8px">🗺️ Walk your garden</button><button>Close</button></div>`;
    b.onclick = e => { if (e.target.classList && e.target.classList.contains('sgwalk')) { b.remove(); walk(); return; } if (e.target === b || e.target.tagName === 'BUTTON') b.remove(); };
    document.body.append(b);
  }
  // 🗺️ Garden Walk (Alex 12/4): the handheld-style garden where every bloom is planted
  function walk() {
    if (typeof openPostit === 'function') return openPostit({ t: 'game', file: 'garden_walk.html', label: '🌼 Garden Walk', full: true });
    window.open('/games/garden_walk.html', '_blank');
  }
  function grow(n) {
    S = load() || S;
    if (S.pts >= FULL) { S.garden.push(S.seed); S.bloomed++; S = Object.assign(fresh(S.bloomed, S.garden.slice(-60)), {}); }   // the bloom moves to the shelf
    const before = S.pts / FULL; S.pts = Math.min(FULL, S.pts + (+n || 0)); save();
    const after = S.pts / FULL; paint(true);
    const marks = [[0.08, '🌱 Your seed sprouted!'], [0.28, '🌿 Leaves are growing!'], [0.48, '🌷 A bud is forming!'], [0.7, '🌸 It’s starting to open!'], [1, '💐 Full bloom! Tap the pot to see it.']];
    for (const [m, msg] of marks) if (before < m && after >= m) { try { (window.toast || (() => {}))(msg, 3500); } catch (e) {} if (m === 1 && window.bubbleReact === undefined) {} }
  }
  window.seedGrow = grow;
  window.seedGarden = { open, state: () => JSON.parse(JSON.stringify(S)), show() { try { localStorage.removeItem('seedGarden.hidden'); } catch (e) {} pot = null; paint(); },
    _svg: svg, _set(p) { S.pts = p; save(); paint(); }, FULL };
  addEventListener('storage', e => { if (e.key === KEY) { S = load() || S; paint(true); } });   // the PHASE Hub (inside the pad) grew it
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', () => paint()); else paint();
})();
