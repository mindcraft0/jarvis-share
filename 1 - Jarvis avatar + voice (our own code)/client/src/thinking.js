// 💭 Thought bubble that stays beside her head while Claude works on an answer (between the quick
// "let me look into that" and the real reply). Server sends {type: 'thinking', on: true|false}.
const CSS = `
#think-bubble { position: fixed; z-index: 880; pointer-events: none; transform: translate(-50%, -50%);
  font-size: 46px; filter: drop-shadow(0 2px 3px rgba(0,0,0,.3)); animation: tb-in .3s ease-out; }
#think-bubble .dots { position: absolute; left: 50%; top: 44%; transform: translate(-50%, -50%);
  font: 900 15px system-ui, sans-serif; color: #5b6b8c; letter-spacing: 2px; white-space: nowrap; }
#think-bubble .dots i { font-style: normal; animation: tb-dot 1.2s infinite; opacity: .25; }
#think-bubble .dots i:nth-child(2) { animation-delay: .2s } #think-bubble .dots i:nth-child(3) { animation-delay: .4s }
@keyframes tb-dot { 30% { opacity: 1 } 60% { opacity: .25 } }
@keyframes tb-in { from { opacity: 0; transform: translate(-50%, -30%) scale(.6) } }
#think-bubble.bob { animation: tb-bob 2.4s ease-in-out infinite; }
@keyframes tb-bob { 50% { margin-top: -6px } }
`;

let el = null, raf = 0, getPos = null, safety = 0;

export function initThinkingBubble(headScreenPos) { getPos = headScreenPos; }

export function setThinking(on) {
  if (!on) {
    cancelAnimationFrame(raf); clearTimeout(safety);
    el?.remove(); el = null;
    return;
  }
  if (el) return;
  if (!document.getElementById('tb-css')) {
    const s = document.createElement('style'); s.id = 'tb-css'; s.textContent = CSS; document.head.appendChild(s);
  }
  el = document.createElement('div');
  el.id = 'think-bubble';
  el.innerHTML = '💭<span class="dots"><i>•</i><i>•</i><i>•</i></span>';
  document.body.appendChild(el);
  setTimeout(() => el?.classList.add('bob'), 300);
  const follow = () => {
    const p = getPos?.();
    if (p && el) { el.style.left = `${p.x + 70 * p.scale}px`; el.style.top = `${p.y - 75 * p.scale}px`; el.style.fontSize = `${46 * p.scale}px`; }
    raf = requestAnimationFrame(follow);
  };
  follow();
  safety = setTimeout(() => setThinking(false), 120000);   // never stuck on screen
}
