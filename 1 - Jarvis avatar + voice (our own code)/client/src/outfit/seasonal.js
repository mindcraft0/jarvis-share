// 🎃🎄 Seasonal backdrop behind Jarvis (Alex 2026-10-29: "around Halloween a spooky background, around Christmas a Christmassy one").
// Pure CSS + emoji, drawn on a fixed layer BEHIND the transparent 3D canvas, so the avatar, buttons and the pad bubble are untouched.
// Picks the season from today's date. Test any season with ?season=halloween|thanksgiving|christmas|newyear, turn it off with
// ?season=off (remembered in localStorage 'jarvis.season'; ?season=auto goes back to the date).
const SEASONS = {
  halloween: {
    bg: 'radial-gradient(circle at 78% 18%, #fff7d1 0 5%, #ffe8a3 5.5% 7%, transparent 7.5%),' +
        'radial-gradient(ellipse at 50% 120%, #1a0f24 0 35%, transparent 36%),' +
        'linear-gradient(180deg, #120a24 0%, #2b1145 45%, #57204a 75%, #8a3b1f 100%)',
    bits: ['🦇', '🦇', '🦇', '🎃', '👻', '🕸️'], n: 14, motion: 'float',
  },
  thanksgiving: {
    bg: 'linear-gradient(180deg, #3b1d0e 0%, #7a3412 45%, #c46a1c 80%, #e8a33d 100%)',
    bits: ['🍂', '🍁', '🍂', '🍁'], n: 16, motion: 'fall',
  },
  christmas: {
    bg: 'radial-gradient(ellipse at 50% 115%, #f4f8ff 0 30%, transparent 31%),' +
        'linear-gradient(180deg, #071226 0%, #0f2a52 55%, #1d4d7a 100%)',
    bits: ['❄️', '❄️', '❄️', '✨', '🎄'], n: 22, motion: 'fall',
  },
  veterans: {   // 🇺🇸 Veterans Day (Alex 11/11/2026): navy sky with stars, red-and-white stripes low down
    bg: 'radial-gradient(circle at 15% 12%, #ffffff22 0 1px, transparent 2px) 0 0/38px 38px,' +
        'repeating-linear-gradient(180deg, transparent 0 62%, #b22234 62% 66%, #f5f5f5 66% 70%, #b22234 70% 74%, #f5f5f5 74% 78%, #b22234 78% 82%, #f5f5f5 82% 86%, #b22234 86% 90%, #f5f5f5 90% 94%, #b22234 94% 100%),' +
        'linear-gradient(180deg, #0a1a3f 0%, #13285e 45%, #1b3a7a 62%)',
    bits: ['⭐', '⭐', '🎖️', '✨', '⭐'], n: 16, motion: 'float',
  },
  july4: null,   // 🎆 filled in below: the Veterans Day look + fireworks
  newyear: {
    bg: 'linear-gradient(180deg, #05050f 0%, #141432 60%, #2a1f4d 100%)',
    bits: ['🎆', '✨', '🎇', '✨'], n: 14, motion: 'float',
  },
};

try { SEASONS.july4 = { ...SEASONS.veterans, bits: ['🎆', '⭐', '🎇', '✨', '⭐'] }; } catch (e) {}

function pickSeason(d = new Date()) {
  const m = d.getMonth() + 1, day = d.getDate(), md = m * 100 + day;
  if (md >= 1015 && md <= 1031) return 'halloween';   // ends on Halloween (Alex 11/1: "Halloween is over")
  if (md === 1111) return 'veterans';                 // 🇺🇸 Veterans Day (yearly, Alex 11/11: keep it as the preset)
  if (md === 704) return 'july4';                     // 🎆 4th of July: same flag look + fireworks (Alex 11/11)
  if (md >= 1115 && md <= 1130) return 'thanksgiving';
  if (md >= 1201 && md <= 1226) return 'christmas';
  if (md >= 1227 || md <= 102) return 'newyear';
  return null;
}

function choose() {
  const q = new URLSearchParams(location.search).get('season');
  try {
    if (q === 'auto') localStorage.removeItem('jarvis.season');
    else if (q) localStorage.setItem('jarvis.season', q);
    const saved = localStorage.getItem('jarvis.season');
    if (saved === 'off') return null;
    if (saved && SEASONS[saved]) return saved;
  } catch (e) {}
  return pickSeason();
}

const name = choose();
if (name) {
  const S = SEASONS[name];
  const css = document.createElement('style');
  css.textContent = `
    body { background: transparent; }
    #season { position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden; background: ${S.bg}; }
    #season i { position: absolute; font-style: normal; opacity: .55; will-change: transform; }
    @keyframes sFall { from { transform: translateY(-12vh) rotate(0deg); } to { transform: translateY(112vh) rotate(260deg); } }
    @keyframes sFloat { 0% { transform: translate(0, 0); } 25% { transform: translate(4vw, -3vh); } 50% { transform: translate(-2vw, -6vh); }
                        75% { transform: translate(-5vw, -2vh); } 100% { transform: translate(0, 0); } }
    html.bubble #season i { opacity: .35; }
    body.transparent #season { display: none; }`;
  document.head.append(css);
  const layer = document.createElement('div'); layer.id = 'season'; layer.dataset.season = name;
  for (let k = 0; k < S.n; k++) {
    const b = document.createElement('i');
    b.textContent = S.bits[k % S.bits.length];
    const size = 14 + Math.random() * 22, dur = (S.motion === 'fall' ? 9 : 7) + Math.random() * 9;
    b.style.cssText = `left:${Math.random() * 96}%;top:${S.motion === 'fall' ? -10 : 8 + Math.random() * 60}%;font-size:${size}px;` +
      `animation:${S.motion === 'fall' ? 'sFall' : 'sFloat'} ${dur}s linear ${-Math.random() * dur}s infinite` + (S.motion === 'float' ? ' alternate' : '');
    layer.append(b);
  }
  (document.body ? Promise.resolve() : new Promise(r => addEventListener('DOMContentLoaded', r, { once: true })))
    .then(() => document.body.prepend(layer));
}
export const currentSeason = name;   // 🎩 seasonal_hat.js reads this (same module instance, so it runs once)
