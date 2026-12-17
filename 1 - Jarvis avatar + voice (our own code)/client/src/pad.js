// Stage 5a: talking with the Jarvis Pad (pad.html embeds this page in an iframe) + follow-me device mode.
// Same message names as the old avatar page, so the pad can switch to this page by changing its AVATAR_URL.
//
// pad -> avatar:  {padPing}            -> reply {avatarPong: {frames, buttons, unlocked, muted}}  (pad's health check)
//                 {padBubble: bool}    bubble mode: avatar hidden, only captions (quiz bubble)
//                 {padCapsOn: bool}    send captions even while hidden (phone-call mode)
//                 {padResetCam: 1}     back to the normal camera
//                 {padMouth: {ms, beats} | 'stop'}   flap her mouth while the PAD plays audio (read-aloud)
//                 {jarvisMic: 'sleep'|'wake'}        music mode -> reply {jarvisMicState: 'asleep'|'awake', ok}
// avatar -> pad:  {padPen: [x, y]}     pen position (the pad's pen cursor follows it over the iframe)
//                 {padSub: {text, on, clip: true}}    the sentence she is saying right now (+ POST pad /api/sub)
//                 {padCap: {who: 'jarvis'|'you', text, on}}   captions for the pad's main screen
//                 GET pad /api/beacon?m=...           error reports from the embedded page

import { ICONS } from './controls.js';

const isLocal = ['127.0.0.1', 'localhost'].includes(location.hostname);
const embedded = window.top !== window.self;
const params = new URLSearchParams(location.search);
export const isHome = isLocal || params.get('home') === '1';     // this copy runs on the home PC (follow-me "pc")
const PAD = isLocal ? 'http://127.0.0.1:8130' : `${location.protocol}//${location.hostname}`;

export function beacon(msg) {
  try { new Image().src = `${PAD}/api/beacon?m=${encodeURIComponent(msg)}&t=${Date.now()}`; } catch {}
}

export function setupPad(J, { voice, frame }) {
  const st = (J.pad = { bubble: false, capsOn: false, micAsleep: false, frames: 0, muted: false });
  if (embedded) document.documentElement.classList.add('embedded');

  // ---- mute button (this device only; follow-me flips it too)
  const btn = document.createElement('button');
  btn.id = 'muteBtn'; btn.type = 'button';
  const paint = () => { btn.innerHTML = st.muted ? ICONS.speakerOff : ICONS.speaker; btn.classList.toggle('off', st.muted); btn.title = st.muted ? 'Her voice is off on this device' : 'Mute her on this device'; };
  const setMuted = (on, save = true) => {
    st.muted = on; voice.setMuted(on); paint();
    if (save) try { localStorage.setItem('jarvis.muted', on ? '1' : '0'); } catch {}
  };
  btn.onclick = (e) => { e.stopPropagation(); setMuted(!st.muted); };
  document.body.appendChild(btn);
  try { setMuted(localStorage.getItem('jarvis.muted') === '1', false); } catch { paint(); }
  J.setMuted = setMuted;

  // ---- follow-me: the server says which device is on
  J.applyDeviceMode = (m) => {
    const on = isHome ? m.pc : m.away;
    setMuted(!on);
    st.mic = on;                                   // the talk loop (stage 5c) listens only where this is true
    if (!isHome) beacon(`device_mode ${m.mode} active=${m.active} -> ${on ? 'ON' : 'OFF'}`);
  };

  // ---- captions + "what she's saying now" for the pad's read-aloud highlight
  J.onClip = (text, on) => {
    if (st.muted || !text) return;                 // only the device that is actually talking reports
    try { fetch(`${PAD}/api/sub`, { method: 'POST', mode: 'no-cors', body: JSON.stringify({ text, on, clip: true }) }).catch(() => {}); } catch {}
    if (embedded) try { parent.postMessage({ padSub: { text, on, clip: true } }, '*'); } catch {}
  };
  J.padCap = (who, text, on) => {
    if (!embedded || !(st.bubble || st.capsOn)) return;
    try { parent.postMessage({ padCap: { who, text, on } }, '*'); } catch {}
  };

  // ---- messages from the pad
  addEventListener('message', (ev) => {
    const d = ev.data; if (!d || typeof d !== 'object') return;
    const reply = (msg) => { try { ev.source?.postMessage(msg, '*'); } catch {} };
    if (d.padPing) reply({ avatarPong: { frames: st.frames, buttons: document.querySelectorAll('button').length, unlocked: voice.unlocked, muted: st.muted } });
    if (typeof d.padBubble === 'boolean') {
      const was = st.bubble; st.bubble = d.padBubble; document.documentElement.classList.toggle('bubble', d.padBubble);
      if (was !== st.bubble) setTimeout(() => {   // 🫧 report to the pad's beacon.log so Claude can check PiP on the iPad
        const c = document.querySelector('canvas'), f0 = st.frames;
        setTimeout(() => beacon(`pip ${st.bubble ? 'ON' : 'off'} ${innerWidth}x${innerHeight} canvas=${c ? getComputedStyle(c).visibility : 'none'} fps=${Math.round((st.frames - f0) / 2)} home=${isHome}`), 2000);
      }, 300);
    }
    if (typeof d.padCapsOn === 'boolean') st.capsOn = d.padCapsOn;
    if (d.padResetCam) (J.resetCamera ? J.resetCamera() : frame('upper'));
    if (d.padMouth) { if (d.padMouth === 'stop') voice.flap(0); else if (d.padMouth.ms > 0) voice.flap(d.padMouth.ms, d.padMouth.beats); }
    if (d.jarvisMic === 'sleep' || d.jarvisMic === 'wake') {
      st.micAsleep = d.jarvisMic === 'sleep';
      J.onMicSleep?.(st.micAsleep);                // stage 5c: actually pause / resume the mic stream
      reply({ jarvisMicState: st.micAsleep ? 'asleep' : 'awake', ok: true });
    }
  });

  // ---- pen position for the pad's pen cursor
  if (embedded) addEventListener('pointermove', (e) => {
    if (e.pointerType === 'pen') parent.postMessage({ padPen: [e.clientX, e.clientY] }, '*');
  }, { passive: true, capture: true });

  // ---- error reports (only when embedded: that's where nobody sees the console)
  if (embedded) {
    addEventListener('error', (e) => beacon(`avatar ERROR ${e.message || ''} ${(e.filename || '').split('/').pop()}:${e.lineno || ''}`));
    addEventListener('unhandledrejection', (e) => beacon(`avatar REJECT ${(e.reason && (e.reason.message || e.reason)) || ''}`));
  }
  return st;
}
