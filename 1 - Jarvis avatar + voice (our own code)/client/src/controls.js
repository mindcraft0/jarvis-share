// Extras on the avatar page (own code): ⚙️ settings gear, ⌨️ typing box, 💬 captions + 🎥 camera buttons,
// Claude-connected dot, and poke-to-react (tap her head/body -> a little reaction).
import * as THREE from 'three';

const ACCENT = { a: 'American', b: 'British', e: 'Spanish', f: 'French', h: 'Hindi', i: 'Italian', j: 'Japanese', p: 'Portuguese', z: 'Chinese' };
export function voiceLabel(v) {
  if (v.startsWith('piper:')) return `${v.slice(6)} · Piper (fastest)`;
  const m = /^([a-z])([fm])_(.+)$/.exec(v); if (!m) return v;
  return `${m[3][0].toUpperCase() + m[3].slice(1)} · ${ACCENT[m[1]] || m[1]} ${m[2] === 'f' ? 'woman' : 'man'}`;
}

// own simple line icons (24x24)
const ICONS = {
  eye: '<svg viewBox="0 0 24 24"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>',
  eyeOff: '<svg viewBox="0 0 24 24"><path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.2M6.6 6.6C3.7 8.4 2 12 2 12s3.5 7 10 7c1.9 0 3.6-.6 5-1.4M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>',
  cc: '<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M10.5 10.2a2.3 2.3 0 1 0 0 3.6M17 10.2a2.3 2.3 0 1 0 0 3.6"/></svg>',
  gear: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
  camera: '<svg viewBox="0 0 24 24"><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.5"/></svg>',
  speaker: '<svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9H4zM16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/></svg>',
  speakerOff: '<svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9H4zM17 9l5 6M22 9l-5 6"/></svg>',
  micDev: '<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M9 7h2M9 10h2M6 11a6 6 0 0 0 12 0M12 17v4M9 21h6"/></svg>',
  micDevOff: '<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v4M9 21h6M4 4l16 16"/></svg>',
  clip: '<svg viewBox="0 0 24 24"><path d="M21 11.5 12.6 19.9a5.5 5.5 0 0 1-7.8-7.8l8.5-8.5a3.7 3.7 0 0 1 5.2 5.2l-8.5 8.5a1.8 1.8 0 0 1-2.6-2.6l7.8-7.8"/></svg>',
  mic: '<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/></svg>',
  send: '<svg viewBox="0 0 24 24"><path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/></svg>',
  sleep: '<svg viewBox="0 0 24 24"><path d="M4 6h6l-6 7h6M14 11h5l-5 6h5"/></svg>',
};
export { ICONS };

const CSS = `
/* right-hand toolbar (own style, made to match the old page's look) */
#toolbar { position: fixed; top: 10px; right: 10px; display: flex; flex-direction: column; gap: 8px; z-index: 950; }
.tb { position: relative; width: 40px; height: 40px; box-sizing: border-box; padding: 0; border-radius: 11px; cursor: pointer;
  display: grid; place-items: center; background: rgba(30,33,46,.72); border: 1px solid rgba(255,255,255,.14);
  color: #e8ecf5; font: 700 16px/1 system-ui, sans-serif; backdrop-filter: blur(6px); transition: background .15s, transform .1s; }
.tb[hidden] { display: none }
.tb:hover { background: rgba(55,60,80,.85) } .tb:active { transform: scale(.94) }
.tb svg, .tb .icon { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
.tb .icon path[d^="M12 14a3"], .tb .icon path[d^="M3 9v6"], .tb .icon path[d^="M21 12.8"], .tb .icon path[d^="M9 4 7.5"] { fill: currentColor; stroke: none }   /* filled icons ported from the old page */
.tb.off { color: #ff8a8a } .tb.dim { opacity: .5 }
.tb .dot { position: absolute; top: 4px; right: 4px; width: 8px; height: 8px; border-radius: 50%; background: #6b7280; }
.tb .dot.on { background: #3ddc84; box-shadow: 0 0 6px #3ddc84 }
.tb.pressed { animation: tb-press .4s } @keyframes tb-press { 50% { background: #2b6cff } }
.tb[data-state="on"] { color: #7ee2a8 } .tb[data-state="denied"] { color: #ff8a8a } .tb[data-state="waiting"] { color: #f6c768 }
html.embedded #toolbar { gap: 6px } html.embedded .tb { width: 34px; height: 34px; border-radius: 9px } html.embedded .tb svg { width: 17px; height: 17px }
html.ui-hidden #toolbar > :not(#hideBtn), html.ui-hidden #voice-overlay { visibility: hidden }
#gear { position: fixed; top: 10px; right: 62px; width: min(330px, 86vw); max-height: 80vh; overflow: auto; z-index: 960; background: rgba(20,22,32,.95);
  color: #eef; border-radius: 16px; padding: 14px 16px; font: 14px system-ui, sans-serif; box-shadow: 0 10px 40px rgba(0,0,0,.4) }
#gear h4 { margin: 0 0 10px; font-size: 16px } #gear label { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin: 8px 0 }
#gear select { max-width: 190px; background: #2a2d3d; color: #fff; border: 0; border-radius: 8px; padding: 5px }
#gear button { background: #2b6cff; color: #fff; border: 0; border-radius: 8px; padding: 6px 10px; cursor: pointer }
#gear .note { opacity: .7; font-size: 12px; margin-top: 8px }
/* 💬 chat bar (ported from the pad's Jarvis chat, 11/2 + 📎 11/11): attach, talk, auto-growing box, Enter sends */
#chatBar { position: fixed; left: 50%; bottom: 16px; transform: translateX(-50%); width: min(640px, 92vw); z-index: 960; }
/* one pill, same look as the toolbar + voice pill: dark glass, thin light border, glows when you type */
#chatBar .jv-bar { display: flex; align-items: flex-end; gap: 4px; padding: 5px 5px 5px 8px; border-radius: 26px; background: rgba(22,25,38,.72);
  border: 1px solid rgba(255,255,255,.14); backdrop-filter: blur(10px); box-shadow: 0 6px 24px rgba(0,0,0,.25); transition: border-color .15s, box-shadow .15s; }
#chatBar .jv-bar:focus-within { border-color: rgba(156,195,255,.55); box-shadow: 0 6px 24px rgba(0,0,0,.25), 0 0 0 3px rgba(79,140,255,.18); }
#chatBar textarea { flex: 1; min-width: 0; resize: none; height: 40px; min-height: 40px; max-height: 140px; box-sizing: border-box; border: 0; outline: none;
  background: transparent; color: #eef; font: 16px/22px system-ui, sans-serif; padding: 9px 6px; overflow-y: hidden; }
#chatBar textarea::placeholder { color: rgba(232,236,245,.45) }
#chatBar textarea.tall { overflow-y: auto; }
#chatBar .jv-btn { flex: none; width: 40px; height: 40px; border: 0; border-radius: 50%; padding: 0; cursor: pointer; display: grid; place-items: center;
  color: rgba(232,236,245,.75); background: transparent; transition: background .15s, color .15s, transform .1s; }
#chatBar .jv-btn:hover { background: rgba(255,255,255,.08); color: #fff } #chatBar .jv-btn:active { transform: scale(.92) }
#chatBar .jv-btn svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.9; stroke-linecap: round; stroke-linejoin: round; }
#chatBar .jv-send { background: #2b6cff; color: #fff } #chatBar .jv-send:hover { background: #4a82ff }
#chatBar .jv-send:disabled { background: rgba(255,255,255,.07); color: rgba(232,236,245,.3); cursor: default }
#chatBar .jv-att { display: inline-flex; align-items: center; gap: 8px; padding: 5px 6px 5px 10px; margin: 0 0 6px 8px; border-radius: 14px;
  background: rgba(22,25,38,.85); border: 1px solid rgba(255,255,255,.14); color: #eef; font-size: 14px; }
#chatBar .jv-att[hidden] { display: none } #chatBar .jv-att img { max-height: 56px; max-width: 90px; border-radius: 8px; }
#chatBar .jv-attx { width: 26px; height: 26px; border: 0; border-radius: 50%; background: rgba(255,255,255,.12); color: #fff; cursor: pointer; }
html.embedded #chatBar { bottom: 8px } html.ui-hidden ~ * #caption, html.ui-hidden #caption { bottom: 6% } html.ui-hidden #chatBar { visibility: hidden }
html.bubble #toolbar, html.bubble .voice-transcript, html.bubble .voice-status { display: none !important }
html.bubble #voice-overlay { top: 0; width: 100vw }
html.bubble .voice-turn-progress:not([hidden]) { position: fixed; top: 1px; left: 3px; right: 3px; width: auto; height: 4px }
html.bubble #chatBar { bottom: 4px; width: calc(100vw - 8px) } html.bubble #chatBar .jv-talk { display: none }
html.bubble #chatBar .jv-bar { padding: 3px 3px 3px 5px } html.bubble #chatBar .jv-btn { width: 32px; height: 32px } html.bubble #chatBar textarea { min-height: 32px; padding: 6px 4px; font: 14px/20px system-ui, sans-serif } html.bubble #chatBar textarea::placeholder { white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
/* voice pill + live transcript (ported old look) */
#voice-overlay { position: fixed; top: 12px; left: 50%; transform: translateX(-50%); z-index: 940; display: flex; flex-direction: column; align-items: center; gap: 8px; pointer-events: none; width: min(560px, 80vw) }
.voice-status { display: flex; align-items: center; gap: 9px; padding: 7px 16px; border-radius: 999px; background: rgba(22,25,38,.78);
  border: 1px solid rgba(255,255,255,.14); color: #e8ecf5; font: 500 14px system-ui, sans-serif; backdrop-filter: blur(6px) }
.voice-status-dot { width: 9px; height: 9px; border-radius: 50%; background: #6b7280 }
.voice-status[data-state="standby"] .voice-status-dot { background: #4f8cff }
.voice-status[data-state="listening"] .voice-status-dot, .voice-status[data-state="wake"] .voice-status-dot { background: #3ddc84; box-shadow: 0 0 12px #3ddc84 }
.voice-status[data-state="thinking"] .voice-status-dot { background: #b388ff; animation: vo-pulse 1s infinite }
.voice-status[data-state="claude"] .voice-status-dot { background: #f59e0b; box-shadow: 0 0 16px rgba(245,158,11,.9); animation: vo-pulse 1.2s ease-in-out infinite }
.voice-status[data-state="offline"] .voice-status-dot { background: #ef4444 }
@keyframes vo-pulse { 50% { opacity: .35 } }
.voice-transcript { max-width: 100%; padding: 8px 14px; border-radius: 14px; background: rgba(22,25,38,.82); color: #fff; font: 500 15px/1.4 system-ui, sans-serif; text-align: center }
.voice-transcript.wake-word-active { box-shadow: 0 0 0 2px #3ddc84, 0 0 22px rgba(61,220,132,.45) }
.voice-turn-progress { width: 60%; height: 4px; border-radius: 2px; background: rgba(255,255,255,.15); overflow: hidden }
.voice-turn-progress-bar { height: 100%; width: 100%; background: #3ddc84 } .voice-turn-progress[data-kind="send"] .voice-turn-progress-bar { background: #f59e0b }
html.embedded #voice-overlay { top: 8px } html.embedded .voice-status { font-size: 12px; padding: 5px 12px }
/* page background: dark (default) or light, behind the see-through 3D canvas; the season layer draws on top of it */
body { background: #f5f6fa; transition: background .35s } body.theme-dark { background: radial-gradient(ellipse at 50% 40%, #23263a 0%, #12131c 70%) }
`;

export function setupControls(J, { server, frame, camera, renderer, vrm, react }) {
  const st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
  const bar = document.createElement('div'); bar.id = 'toolbar'; document.body.appendChild(bar);
  const btn = (id, icon, title, onclick) => { const b = document.createElement('button'); b.id = id; b.className = 'tb'; b.type = 'button';
    b.innerHTML = icon; b.title = title; b.onclick = (e) => { e.stopPropagation(); onclick(b); }; bar.appendChild(b); return b; };
  J.toolbar = bar;
  // 👁 hide/show all buttons (own version of the old page's hide button)
  let hidden = false;
  const hideBtn = btn('hideBtn', ICONS.eye, 'Hide / show these buttons', () => { hidden = !hidden;
    document.documentElement.classList.toggle('ui-hidden', hidden); hideBtn.innerHTML = hidden ? ICONS.eyeOff : ICONS.eye; });
  const post = (p, body) => fetch(server + p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then((r) => r.json());

  // ---- 💬 captions on/off (this device) + 🎥 camera reset
  let capsOn = (() => { try { return localStorage.getItem('jarvis.captions') !== 'off'; } catch { return true; } })();
  const capBtn = btn('capBtn', ICONS.cc, 'Captions on/off', (b) => { capsOn = !capsOn; try { localStorage.setItem('jarvis.captions', capsOn ? 'on' : 'off'); } catch {} paintCaps(); });
  const paintCaps = () => { capBtn.classList.toggle('dim', !capsOn); J.captionsOn = capsOn; }; paintCaps();
  J.addCamera = () => btn('camBtn', ICONS.camera, 'Reset camera (drag to move the view, scroll to zoom)', () => (J.resetCamera ? J.resetCamera() : frame('upper')));

  // ---- Claude dot
  J.addClaude = () => { const jb = btn('claudeBtn', 'J<span class="dot"></span>', 'Claude', () => {}); jb.style.cursor = 'default'; return jb.querySelector('.dot'); };
  let dot = { classList: { toggle() {} } }; J.setClaudeDot = (d) => { dot = d; poll(); };
  const poll = async () => { try { const r = await (await fetch(server + '/claude_status', { cache: 'no-store' })).json();
    dot.classList.toggle('on', r.connected); const jb = document.getElementById('claudeBtn'); if (jb) jb.title = r.connected ? 'Claude (Jarvis) is connected' : 'Claude is not connected'; } catch {} };
  poll(); setInterval(poll, 5000);

  // ---- 💬 chat bar (from the pad's Jarvis chat): 📎 picture/file, 🎙 talk, Enter sends, Ctrl+V pastes a picture
  const cb = document.createElement('div'); cb.id = 'chatBar';
  cb.innerHTML = '<div class="jv-att" hidden></div><div class="jv-bar"><button class="jv-btn jv-clip" type="button" title="Attach a picture or file">' + ICONS.clip + '</button>'
    + '<input type="file" hidden><textarea rows="1" placeholder="Message Jarvis…" enterkeyhint="send"></textarea>'
    + '<button class="jv-btn jv-talk" type="button" title="Talk instead (push-to-talk)">' + ICONS.mic + '</button>'
    + '<button class="jv-btn jv-send" type="button" title="Send (Enter)" disabled>' + ICONS.send + '</button></div>';
  document.body.appendChild(cb);
  const ta = cb.querySelector('textarea'), sendB = cb.querySelector('.jv-send'), fin = cb.querySelector('input'), att = cb.querySelector('.jv-att');
  let pic = null, file = null, busy = false;
  try { ta.value = localStorage.getItem('jarvis.chatDraft') || ''; } catch {}
  const grow = () => {   // empty = one line (an empty box measured its wrapped placeholder and got tall in the narrow PiP bubble)
    const base = parseFloat(getComputedStyle(ta).minHeight) || 40;
    ta.style.height = base + 'px';
    if (ta.value) ta.style.height = Math.min(Math.max(base, ta.scrollHeight), 140) + 'px';
    ta.classList.toggle('tall', !!ta.value && ta.scrollHeight > 140); };
  addEventListener('resize', () => grow());
  new MutationObserver(() => grow()).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });   // PiP bubble on/off
  const ready = () => { sendB.disabled = !(ta.value.trim() || pic || file); };
  const chip = () => { att.innerHTML = ''; att.hidden = !pic && !file;
    if (pic) { const im = document.createElement('img'); im.src = pic; att.append(im); }
    if (file) att.append('📎 ' + file.name);
    const x = document.createElement('button'); x.className = 'jv-attx'; x.textContent = '✕'; x.title = 'Remove attachment';
    x.onclick = () => { pic = file = null; chip(); ready(); }; att.append(x); };
  const pick = (f) => { if (!f) return; if (f.size > 25e6) { J.voicePill?.({ state: 'offline', transcript: 'That file is over 25 MB' }); return; }
    const rd = new FileReader();
    rd.onload = () => { if (f.type.startsWith('image/')) pic = rd.result; else file = { name: f.name, b64: String(rd.result).split(',')[1] || '' }; chip(); ready(); };
    rd.readAsDataURL(f); };
  cb.querySelector('.jv-clip').onclick = () => fin.click();
  fin.onchange = () => { pick(fin.files[0]); fin.value = ''; };
  cb.querySelector('.jv-talk').onclick = () => fetch(server + '/ptt', { method: 'POST' }).catch(() => {});
  ta.oninput = () => { grow(); ready(); try { localStorage.setItem('jarvis.chatDraft', ta.value); } catch {} };
  ta.addEventListener('paste', (e) => { const it = [...(e.clipboardData?.items || [])].find((x) => x.type.startsWith('image/')); if (!it) return; e.preventDefault(); pick(it.getAsFile()); });
  const go = async () => { const text = ta.value.trim(); if ((!text && !pic && !file) || busy) return; busy = true; sendB.disabled = true;
    const r = await post('/send_message', { text, img: pic, file }).catch(() => ({ ok: false }));
    busy = false;
    if (r.ok) { ta.value = ''; pic = file = null; chip(); grow(); try { localStorage.removeItem('jarvis.chatDraft'); } catch {}
      J.voicePill?.({ state: r.claude ? 'claude' : 'offline', transcript: text || '📎 attachment' }); }
    else J.voicePill?.({ state: 'offline', transcript: '⚠️ Didn\'t send: ' + (r.error || 'Jarvis not reachable') });
    ready(); };
  ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); go(); } });
  sendB.addEventListener('pointerdown', (e) => e.preventDefault()); sendB.onclick = go;
  for (const ev of ['pointerdown', 'keydown', 'wheel']) cb.addEventListener(ev, (e) => e.stopPropagation());
  setTimeout(() => { grow(); ready(); }, 0);

  // ---- ⚙️ gear
  let panel = null;
  btn('gearBtn', ICONS.gear, 'Settings', async () => {
    if (panel) { panel.remove(); panel = null; return; }
    panel = document.createElement('div'); panel.id = 'gear'; panel.innerHTML = '<h4>⚙️ Jarvis settings</h4><div class="note">Loading…</div>';
    panel.addEventListener('pointerdown', (e) => e.stopPropagation());
    document.body.appendChild(panel);
    let d; try { d = await (await fetch(server + '/settings')).json(); } catch { panel.querySelector('.note').textContent = 'Server not reachable.'; return; }
    const c = d.current, onoff = (k, label) => `<label>${label}<select name="${k}"><option>on</option><option>off</option></select></label>`;
    panel.innerHTML = `<h4>⚙️ Jarvis settings</h4>
      <label>Voice<select name="voice">${d.voices.map((v) => `<option value="${v}">${voiceLabel(v)}</option>`).join('')}</select></label>
      <label><span></span><button type="button" class="pv">▶ Preview voice</button></label>
      <label>Reaction sounds<select name="reaction_sounds"><option value="mix">mix</option><option value="cute">cute only</option><option value="meme">meme only</option><option value="off">off</option></select></label>
      ${onoff('reaction_fx', 'Pop-up effects')}${onoff('reaction_lights', 'Stage lights')}${onoff('idle_moves', 'Idle fidgets')}${onoff('anki_reactions', 'Anki reactions')}
      <label>Keep listening after she answers<select name="followup_s"><option value="0">off</option><option value="5">5 s</option><option value="8">8 s</option><option value="12">12 s</option></select></label>
      <div class="note">Saved for every device. Captions 💬 and camera 🎥 are per device.</div>`;
    for (const sel of panel.querySelectorAll('select')) {
      sel.value = String(c[sel.name]);
      sel.onchange = () => post('/settings', { [sel.name]: sel.name === 'followup_s' ? Number(sel.value) : sel.value });
    }
    panel.querySelector('.pv').onclick = () => post('/settings/preview', { voice: panel.querySelector('[name=voice]').value });
  });

  // ---- 👆 click her: a cute squeak every time (made in code, no sound file). Cheeky spots (chest, hips, thighs) = she gets
  //      mad and swings (ported from our 10/24 "cheeky clicks"); poke again while she's glaring = extra mad. Not while she's busy.
  if (J.voice?.ctx) { _ctx = J.voice.ctx; loadToy(_ctx); }   // preload the recorded squeak right away
  const CHEEKY = ['chest', 'upperChest', 'hips', 'leftUpperLeg', 'rightUpperLeg'];
  const BONES = ['head', 'neck', 'chest', 'upperChest', 'spine', 'hips', 'leftUpperLeg', 'rightUpperLeg', 'leftLowerLeg', 'rightLowerLeg',
    'leftUpperArm', 'rightUpperArm', 'leftLowerArm', 'rightLowerArm', 'leftHand', 'rightHand', 'leftFoot', 'rightFoot'];
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), bp = new THREE.Vector3(); let down = null, cooldown = 0, angryUntil = 0;
  const region = (pt) => { let best = null, bd = 1e9;
    for (const n of BONES) { const b = vrm.humanoid.getNormalizedBoneNode(n); if (!b) continue; const d = b.getWorldPosition(bp).distanceTo(pt); if (d < bd) { bd = d; best = n; } }
    return best; };
  renderer.domElement.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY, performance.now()]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 8 || performance.now() - down[2] > 450) return;   // a drag = moving the camera
    ndc.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1); ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObject(vrm.scene, true)[0]; if (!hit) return;
    squeak(J);
    const part = region(hit.point); J.lastPoke = part;
    if (!CHEEKY.includes(part) || J.isBusy?.() || performance.now() < cooldown) return;
    const again = performance.now() < angryUntil;
    cooldown = performance.now() + 2000; angryUntil = performance.now() + 7000;
    J.face?.set('angry', { hold: 7000 });
    J.play?.(Math.random() < 0.5 ? 'Cross Punch' : 'Punch Combo');
    if (again || Math.random() < 0.5) J.light?.('angry', 3500);
    if (again || Math.random() < 0.6) J.fx?.('anger');
  });
}

// 🐭 click squeak: Alex's own squeaky toy (/sounds/squeak.wav, recorded in squeak-recorder.html) if there is one,
// else a squeaky-toy "squee!" made with Web Audio (no file). Respects the 🔇 button.
let toyBuf = null, toyLoad = null, _ctx = null;   // toyLoad: promise -> AudioBuffer, or null if there's no recording (404)
function loadToy(ctx) {
  toyLoad = fetch('/sounds/squeak.wav?t=' + Date.now(), { cache: 'no-store' })
    .then((r) => (r.ok ? r.arrayBuffer() : null)).then((ab) => (ab ? ctx.decodeAudioData(ab) : null))
    .then((b) => { if (b) toyBuf = b; return b; }).catch(() => null);
  return toyLoad;
}
export function reloadSqueak() { if (_ctx) loadToy(_ctx); }   // keep playing the old buffer until the new one is ready
function playToy(ctx, J) { const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = toyBuf; g.gain.value = 0.55; s.connect(g).connect(J.voice.gain); s.start(); }
export function squeak(J) {
  const ctx = J.voice?.ctx; if (!ctx || ctx.state !== 'running' || J.pad?.muted) return;
  if (!toyLoad) { _ctx = ctx; loadToy(ctx); }
  if (toyBuf) { playToy(ctx, J); return; }
  // not loaded yet: wait for it (only the very first click after a page load). Code squeak ONLY if there's no recording at all.
  toyLoad.then((b) => (b ? playToy(ctx, J) : codeSqueak(ctx, J.voice.gain)));
}
function codeSqueak(ctx, out) {
  const t = ctx.currentTime, base = 1250 + Math.random() * 250;            // a little different each time
  const o = ctx.createOscillator(), o2 = ctx.createOscillator(), g = ctx.createGain(), f = ctx.createBiquadFilter();
  o.type = 'triangle'; o2.type = 'sine';
  for (const [osc, mul] of [[o, 1], [o2, 2.01]]) {                         // a soft overtone makes it "rubbery"
    osc.frequency.setValueAtTime(base * 0.62 * mul, t);
    osc.frequency.exponentialRampToValueAtTime(base * 1.35 * mul, t + 0.07);
    osc.frequency.exponentialRampToValueAtTime(base * 0.95 * mul, t + 0.16);
  }
  f.type = 'bandpass'; f.frequency.value = base * 1.2; f.Q.value = 1.4;
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.28, t + 0.015);
  g.gain.setValueAtTime(0.28, t + 0.09); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.19);
  const g2 = ctx.createGain(); g2.gain.value = 0.25;
  o.connect(f); o2.connect(g2).connect(f); f.connect(g).connect(out);
  o.start(t); o2.start(t); o.stop(t + 0.2); o2.stop(t + 0.2);
}
