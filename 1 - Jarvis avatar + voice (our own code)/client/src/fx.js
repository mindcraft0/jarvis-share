// Anime-style pop-up effects next to her head for Anki reactions: sparkles, fire, confetti,
// sweat drop, rain cloud, anger mark, zzz, "!". Pure DOM + CSS, no assets.
// Server sends {type: "fx", kind}; app.js calls playFx(kind, headScreenPos).

const STYLE = `
.rfx { position: fixed; pointer-events: none; z-index: 900; font-size: 34px; line-height: 1;
       transform: translate(-50%, -50%); will-change: transform, opacity;
       filter: drop-shadow(0 2px 3px rgba(0,0,0,.35)); }
@keyframes rfx-rise   { 0% { opacity: 0; transform: translate(-50%,-50%) scale(.4) }
                        15% { opacity: 1; transform: translate(-50%,-50%) scale(1.15) }
                        100% { opacity: 0; transform: translate(calc(-50% + var(--dx)), calc(-50% + var(--dy))) scale(.9) rotate(var(--rot)) } }
@keyframes rfx-pop    { 0% { opacity: 0; transform: translate(-50%,-50%) scale(.2) }
                        20% { opacity: 1; transform: translate(-50%,-50%) scale(1.3) }
                        35% { transform: translate(-50%,-50%) scale(1) }
                        80% { opacity: 1 } 100% { opacity: 0; transform: translate(-50%,-50%) scale(1) } }
@keyframes rfx-pulse  { 0%,100% { transform: translate(-50%,-50%) scale(1) } 50% { transform: translate(-50%,-50%) scale(1.25) } }
@keyframes rfx-slide  { 0% { opacity: 0; transform: translate(-50%,-80%) } 20% { opacity: 1 }
                        100% { opacity: 0; transform: translate(-50%, 40%) } }
@keyframes rfx-fall   { 0% { opacity: 1; transform: translate(-50%,-50%) rotate(0) }
                        100% { opacity: 0; transform: translate(calc(-50% + var(--dx)), calc(-50% + var(--dy))) rotate(var(--rot)) } }
.rfx-confetti { width: 9px; height: 14px; border-radius: 2px; }
`;

let styled = false;
function ensureStyle() {
  if (styled) return;
  const s = document.createElement('style');
  s.textContent = STYLE;
  document.head.appendChild(s);
  styled = true;
}

function spawn(text, x, y, { anim = 'rfx-rise', ms = 1400, dx = 0, dy = -90, rot = 0, size = 34, delay = 0, cls = '', bg = '' } = {}) {
  const el = document.createElement('div');
  el.className = `rfx ${cls}`;
  el.textContent = text;
  el.style.left = `${x}px`;
  el.style.top = `${y}px`;
  el.style.fontSize = `${size}px`;
  if (bg) el.style.background = bg;
  el.style.setProperty('--dx', `${dx}px`);
  el.style.setProperty('--dy', `${dy}px`);
  el.style.setProperty('--rot', `${rot}deg`);
  el.style.animation = `${anim} ${ms}ms ease-out ${delay}ms forwards`;
  el.style.opacity = '0';
  document.body.appendChild(el);
  setTimeout(() => el.remove(), ms + delay + 50);
}

const rnd = (a, b) => a + Math.random() * (b - a);

const EFFECTS = {
  sparkle(x, y, s) {               // small win: sparkles around her head
    for (let i = 0; i < 7; i++) {
      const a = rnd(0, Math.PI * 2), r = rnd(40, 90) * s;
      spawn(Math.random() < .75 ? '✨' : '⭐', x + Math.cos(a) * r, y + Math.sin(a) * r * .8,
            { dx: rnd(-20, 20), dy: rnd(-60, -30), rot: rnd(-40, 40), size: rnd(22, 34) * s, delay: i * 90, ms: 1200 });
    }
  },
  fire(x, y, s) {                  // on fire: flames shoot up both sides
    for (let i = 0; i < 6; i++) {
      const side = i % 2 ? 1 : -1;
      spawn('🔥', x + side * rnd(60, 95) * s, y + rnd(10, 60) * s,
            { dx: side * rnd(0, 15), dy: rnd(-110, -70), size: rnd(28, 40) * s, delay: i * 110, ms: 1300 });
    }
    EFFECTS.sparkle(x, y, s * .8);
  },
  confetti(x, y, s) {              // big streak / session done
    const colors = ['#ff5d8f', '#ffd166', '#06d6a0', '#4cc9f0', '#b388ff', '#ff9f1c'];
    for (let i = 0; i < 36; i++) {
      spawn('', x + rnd(-40, 40) * s, y - 40 * s,
            { anim: 'rfx-fall', cls: 'rfx-confetti', bg: colors[i % colors.length], dx: rnd(-220, 220) * s,
              dy: rnd(120, 320) * s, rot: rnd(-540, 540), delay: rnd(0, 250), ms: rnd(1400, 2200) });
    }
    spawn('🎉', x - 80 * s, y - 50 * s, { anim: 'rfx-pop', size: 44 * s, ms: 1800 });
    spawn('🎊', x + 80 * s, y - 50 * s, { anim: 'rfx-pop', size: 44 * s, ms: 1800, delay: 120 });
  },
  sweat(x, y, s) {                 // anime sweat drop on her temple
    spawn('💧', x + 55 * s, y - 25 * s, { anim: 'rfx-slide', size: 30 * s, ms: 2200 });
  },
  gloom(x, y, s) {                 // little rain cloud over her head
    spawn('🌧️', x, y - 95 * s, { anim: 'rfx-pop', size: 46 * s, ms: 2600 });
    spawn('💧', x + 45 * s, y - 20 * s, { anim: 'rfx-slide', size: 24 * s, ms: 2200, delay: 300 });
  },
  anger(x, y, s) {                 // 💢 vein mark, pulsing
    spawn('💢', x + 50 * s, y - 55 * s, { anim: 'rfx-pop', size: 38 * s, ms: 1800 });
  },
  zzz(x, y, s) {                   // sleepy
    ['z', 'Z', 'Z'].forEach((t, i) =>
      spawn('💤', x + (40 + i * 18) * s, y - (40 + i * 20) * s,
            { dx: 30, dy: -70, size: (20 + i * 8) * s, delay: i * 350, ms: 1800 }));
  },
  surprise(x, y, s) {              // ❗ above her head
    spawn('❗', x + 10 * s, y - 100 * s, { anim: 'rfx-pop', size: 50 * s, ms: 1500 });
  },
  relief(x, y, s) {                // phew puff + a little sparkle
    spawn('💨', x + 55 * s, y + 25 * s, { dx: 50, dy: 0, size: 30 * s, ms: 1300 });
    spawn('✨', x - 50 * s, y - 40 * s, { anim: 'rfx-pop', size: 28 * s, ms: 1300, delay: 200 });
  },
  think(x, y, s) {                 // 💭 thought bubble with "..." while Claude works on an answer
    spawn('💭', x + 70 * s, y - 70 * s, { anim: 'rfx-pop', size: 46 * s, ms: 3200 });
    ['•', '•', '•'].forEach((d, i) => spawn(d, x + (58 + i * 12) * s, y - 76 * s,
      { anim: 'rfx-pop', size: 16 * s, ms: 2600, delay: 350 + i * 250 }));
  },
  hearts(x, y, s) {
    for (let i = 0; i < 5; i++)
      spawn(['💕', '💖', '💗'][i % 3], x + rnd(-70, 70) * s, y + rnd(-20, 30) * s,
            { dx: rnd(-20, 20), dy: rnd(-110, -70), size: rnd(24, 34) * s, delay: i * 150, ms: 1600 });
  },
};

export const FX_KINDS = Object.keys(EFFECTS);

/** kind: one of FX_KINDS. pos: {x, y, scale} = her head on screen (CSS px), scale ~ head size. */
export function playFx(kind, pos) {
  const fn = EFFECTS[kind];
  if (!fn || !pos) return;
  ensureStyle();
  fn(pos.x, pos.y, pos.scale || 1);
}
