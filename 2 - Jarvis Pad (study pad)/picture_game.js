// 🎮 Picture quiz game engine (shared HTML export). Mirrors Jarvis Pad quiz habits (Alex 11/8):
// pick -> "how sure? 1-5" -> reveal · ✕ cross off choices · 🤷 I don't know · 💪 Grit · 🎯 Mastery (misses come back)
// · 📥 Misses last (on = misses wait for the end, off = they come back a few questions later) · 🍀 lucky guess (1-2) comes back.
const S = k => { try { return localStorage.getItem('pg.' + k); } catch { return null; } };
const W = (k, v) => { try { localStorage.setItem('pg.' + k, v); } catch {} };
let grit = S('grit') !== '0', mastery = S('mastery') !== '0', missLast = S('misslast') !== '0';
let queue = [], pos = 0, score = 0, streak = 0, best = 0, firstRight = 0, seenFirst = new Set(), total = D.qs.length, answered = 0;
const app = document.getElementById('app'), $ = h => { const d = document.createElement('div'); d.innerHTML = h; return d.firstElementChild; };
const shuf = a => { for (let k = a.length - 1; k > 0; k--) { const j = Math.floor(Math.random() * (k + 1)); [a[k], a[j]] = [a[j], a[k]]; } return a; };
function pop(t, c) { const p = $('<div class="pop" style="color:' + c + '">' + t + '</div>'); document.body.append(p); setTimeout(() => p.remove(), 900); }
function toggles() {
  const r = $('<div class="top" style="margin-top:8px"></div>');
  [['🎯 Mastery', () => mastery, v => { mastery = v; W('mastery', v ? 1 : 0); }, 'Mastery: questions you miss (or get right with a 1-2 guess) come back until you get them right'],
   ['📥 Misses last', () => missLast, v => { missLast = v; W('misslast', v ? 1 : 0); }, 'Misses last: ON = missed questions wait until the end of the pile. OFF = they come back about 4 questions later'],
   ['💪 Grit', () => grit, v => { grit = v; W('grit', v ? 1 : 0); }, 'Grit: a wrong pick turns red and you keep picking until you find the right answer (it still counts as a miss)']].forEach(([n, g, s, tip]) => {
    const b = $('<span class="pill tog" data-tip="' + tip + '">' + n + ': ' + (g() ? 'ON' : 'off') + '</span>');
    b.onclick = () => { s(!g()); b.textContent = n + ': ' + (g() ? 'ON' : 'off'); }; r.append(b); });
  return r;
}
function start(shuffle) { queue = D.qs.map((_, k) => k); if (shuffle) shuf(queue); pos = 0; score = 0; streak = 0; best = 0; firstRight = 0; answered = 0; seenFirst = new Set(); show(); }
function intro() {
  app.innerHTML = '';
  const box = $('<div class="start"><div class="big">🫀🎮</div><h1>' + document.title + '</h1><p>' + total + ' picture questions. Pick an answer, say how sure you are, then see if you got it. ✕ crosses off a choice. 🎯 Mastery brings misses (and lucky guesses) back. Keys: A-D pick, 1-5 sure, Enter next.</p></div>');
  box.append(toggles());
  const a = $('<button class="next">▶ Play in lecture order</button>'); a.onclick = () => start(false);
  const b = $('<button class="next" style="background:#7c3aed">🔀 Play shuffled</button>'); b.onclick = () => start(true);
  box.append(a, b); app.append(box);
}
function requeue(qi) {                                                    // 🎯 a miss / lucky guess comes back
  if (!mastery) return;
  if (missLast) queue.push(qi); else queue.splice(Math.min(queue.length, pos + 4), 0, qi);
}
function show() {
  if (pos >= queue.length) return finish();
  const qi = queue[pos], it = D.qs[qi], first = !seenFirst.has(qi); seenFirst.add(qi);
  app.innerHTML = '';
  const head = $('<div class="top"><span class="pill">⭐ ' + score + '</span><span class="pill streak">🔥 ' + streak + '</span><span class="pill">' + Math.min(pos + 1, queue.length) + ' / ' + queue.length + (first ? '' : ' · 🔁 again') + '</span></div>');
  const bar = $('<div class="bar"><i></i></div>'); bar.firstChild.style.width = (100 * pos / queue.length) + '%';
  const card = $('<div class="card"></div>'); card.append($('<div class="topic">' + it.t + '</div>'), $('<div class="q">' + it.q + '</div>'));
  if (it.img) { const im = document.createElement('img'); im.src = D.imgs[it.img]; card.append(im); }
  let revealed = false, missed = false, picked = null;
  const order = shuf(it.c.map((_, k) => k)), btns = [];
  const reveal = (k, conf) => {                                           // k = choice index, -1 = I don't know
    const ok = k === it.a;
    if (!ok) {
      if (k >= 0) { btns[k].b.classList.add('no'); if (it.traps && it.traps[k]) card.insertBefore($('<div class="trap">🪤 ' + it.traps[k] + '</div>'), card.querySelector('.idkrow')); }
      if (!missed) { missed = true; streak = 0; requeue(qi); pop(k < 0 ? '🤷' : '✗', '#ef4444'); }
      if (grit && k >= 0) { picked = null; card.querySelectorAll('.conf').forEach(x => x.remove()); return; }   // 💪 keep picking
    }
    revealed = true; answered++;
    btns[it.a].b.classList.add('ok');
    if (ok && !missed) {
      const lucky = conf && conf <= 2;
      if (first && !lucky) firstRight++;
      streak++; best = Math.max(best, streak); const pts = (lucky ? 5 : 10) + Math.min(streak - 1, 5) * 2; score += pts;
      pop('+' + pts + (lucky ? ' 🍀' : streak > 2 ? ' 🔥x' + streak : ''), '#22c55e');
      if (lucky) requeue(qi);
    }
    const msg = ok && !missed ? (conf && conf <= 2 ? '🍀 <b>Right, but a guess.</b> It will come back. ' : '✅ ') : '❌ ';
    card.append($('<div class="why">' + msg + it.why + (it.baby ? '<br><br>👶 ' + it.baby : '') + '</div>'));
    const n = $('<button class="next">Next ➜</button>'); n.onclick = () => { pos++; show(); }; card.append(n);
    card.querySelectorAll('.conf').forEach(x => x.remove());
  };
  const askConf = k => {                                                  // pick -> how sure? -> reveal
    if (revealed) return;
    if (missed && grit) return reveal(k, 0);                              // grit retries: no rating needed
    picked = k; btns.forEach(x => x.b.classList.remove('picked')); btns[k].b.classList.add('picked');
    card.querySelectorAll('.conf').forEach(x => x.remove());
    const c = $('<div class="conf"><span style="width:100%;color:#9aa4b8">How sure? 1 = pure guess · 5 = sure</span></div>');
    [1, 2, 3, 4, 5].forEach(v => { const cb = $('<button>' + v + '</button>'); cb.onclick = () => reveal(k, v); c.append(cb); });
    btns[k].row.after(c);
  };
  order.forEach((k, n) => {
    const row = $('<div class="chrow"></div>');
    const b = $('<button class="ch">' + String.fromCharCode(65 + n) + '. ' + it.c[k] + '</button>');
    const x = $('<button class="xo" title="Cross off this choice">✕</button>');
    b.onclick = () => { if (!b.classList.contains('off')) askConf(k); };
    x.onclick = () => { if (revealed) return; const off = b.classList.toggle('off'); x.textContent = off ? '👁' : '✕'; };
    row.append(b, x); card.append(row); btns[k] = { b, row, n };
  });
  const idkRow = $('<div class="idkrow"></div>'), idk = $('<button class="ch idk">🤷 I don\'t know</button>');
  idk.onclick = () => { if (!revealed) reveal(-1, 0); }; idkRow.append(idk); card.append(idkRow);
  btns.byLetter = order;
  app.append(head, toggles(), bar, card); window.scrollTo(0, 0);   // settings stay visible while playing (Alex 11/8)
}
function finish() {
  const pct = Math.round(100 * firstRight / total); app.innerHTML = '';
  const box = $('<div class="start"><div class="big">' + (pct >= 90 ? '🏆' : pct >= 75 ? '🎉' : '💪') + '</div><h1>' + pct + '% right on the first try</h1><p>⭐ ' + score + ' points · best streak 🔥 ' + best + '</p></div>');
  const a = $('<button class="next">Play again</button>'); a.onclick = intro; box.append(a); app.append(box);
}
document.addEventListener('keydown', e => {
  const card = document.querySelector('.card'); if (!card) { if (e.key === 'Enter') { const n = document.querySelector('.next'); n && n.click(); } return; }
  const k = 'abcd'.indexOf(e.key.toLowerCase());
  if (k >= 0) { const b = card.querySelectorAll('.chrow .ch')[k]; b && b.click(); }
  else if ('12345'.includes(e.key)) { const c = card.querySelectorAll('.conf button')[+e.key - 1]; c && c.click(); }
  else if (e.key === 'Enter') { const n = card.querySelector('.next'); n && n.click(); }
});
intro();
