// Study-break UI: the "take a break?" card (remote X = yes, B = no, or click) and a big countdown.
// Driven by server messages: break_prompt {minutes, seconds}, break_timer {seconds}, break_over, break_end.
// (Ported from our Riko-build add-on, 10/17. Own code.)
let HTTP_URL = '';
export function setBreakServer(url) { HTTP_URL = url; }

const CSS = `
#brk { position: fixed; left: 50%; top: 18%; transform: translateX(-50%); z-index: 1000;
       font-family: system-ui, Segoe UI, sans-serif; text-align: center; pointer-events: auto;
       background: rgba(20, 22, 36, .86); color: #fff; border-radius: 22px; padding: 18px 24px 16px;
       box-shadow: 0 10px 40px rgba(0,0,0,.35); backdrop-filter: blur(6px); min-width: 250px;
       animation: brk-in .35s ease-out; }
@keyframes brk-in { from { opacity: 0; transform: translate(-50%, -14px) scale(.96) } }
#brk h3 { margin: 0 0 10px; font-size: 19px; font-weight: 650 }
#brk .row { display: flex; gap: 12px; justify-content: center; margin-top: 4px }
#brk button { border: 0; border-radius: 14px; padding: 9px 16px; font-size: 15px; font-weight: 650; cursor: pointer;
              color: #fff; display: flex; align-items: center; gap: 8px }
#brk .yes { background: #2fae6a } #brk .no { background: #5a5f78 }
#brk .key { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%;
            background: rgba(255,255,255,.22); font-size: 13px }
#brk .bar { height: 4px; border-radius: 2px; background: rgba(255,255,255,.18); margin-top: 14px; overflow: hidden }
#brk .bar i { display: block; height: 100%; background: #9ad1ff; width: 100% }
#brk .ring { position: relative; width: 170px; height: 170px; margin: 4px auto 6px }
#brk .ring svg { transform: rotate(-90deg) }
#brk .ring .t { position: absolute; inset: 0; display: grid; place-items: center; font-size: 40px; font-weight: 700;
                font-variant-numeric: tabular-nums }
#brk .sub { font-size: 13px; opacity: .8 }
`;

let box = null, tick = null;

function ensure() {
  if (!document.getElementById('brk-css')) {
    const s = document.createElement('style'); s.id = 'brk-css'; s.textContent = CSS; document.head.appendChild(s);
  }
  if (!box) { box = document.createElement('div'); box.id = 'brk'; document.body.appendChild(box); }
  clearInterval(tick);
  return box;
}

function hide() { clearInterval(tick); box?.remove(); box = null; }

const answer = (a) => fetch(`${HTTP_URL}/break_answer`, { method: 'POST',
  headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ answer: a }) }).catch(() => {});

function prompt({ minutes = 5, seconds = 30 }) {
  const b = ensure();
  b.innerHTML = `<h3>☕ Take a ${minutes}-minute break?</h3>
    <div class="row"><button class="yes"><span class="key">X</span>Yes</button>
    <button class="no"><span class="key">B</span>No</button></div><div class="bar"><i></i></div>`;
  b.querySelector('.yes').onclick = () => answer('yes');
  b.querySelector('.no').onclick = () => answer('no');
  const bar = b.querySelector('.bar i'), t0 = Date.now();
  tick = setInterval(() => {
    const left = 1 - (Date.now() - t0) / (seconds * 1000);
    bar.style.width = `${Math.max(0, left) * 100}%`;
    if (left <= 0) hide();
  }, 100);
}

function timer({ seconds = 300 }) {
  const b = ensure();
  const R = 74, C = 2 * Math.PI * R;
  b.innerHTML = `<h3>☕ Break time</h3><div class="ring"><svg width="170" height="170">
    <circle cx="85" cy="85" r="${R}" stroke="rgba(255,255,255,.15)" stroke-width="10" fill="none"/>
    <circle class="arc" cx="85" cy="85" r="${R}" stroke="#9ad1ff" stroke-width="10" fill="none"
      stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="0"/></svg><div class="t"></div></div>
    <div class="sub">Stretch, water, eyes off the screen. Answer a card to come back early.</div>`;
  const arc = b.querySelector('.arc'), t = b.querySelector('.t'), end = Date.now() + seconds * 1000;
  const draw = () => {
    const left = Math.max(0, end - Date.now());
    const m = Math.floor(left / 60000), s = Math.floor((left % 60000) / 1000);
    t.textContent = `${m}:${String(s).padStart(2, '0')}`;
    arc.setAttribute('stroke-dashoffset', String(C * (1 - left / (seconds * 1000))));
  };
  draw();
  tick = setInterval(draw, 250);
}

function over() {
  const b = ensure();
  b.innerHTML = `<h3>⏰ Break's over!</h3><div class="sub">Answer a card to jump back in.</div>`;
}

export function handleBreakMessage(msg) {
  if (msg.type === 'break_prompt') prompt(msg);
  else if (msg.type === 'break_timer') timer(msg);
  else if (msg.type === 'break_over') over();
  else if (msg.type === 'break_end') hide();
}
