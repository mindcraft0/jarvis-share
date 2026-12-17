// Talking UI, ported from Alex's chat4 extension (sidepanel.js voice mode).
// The talk loop (server/asr/wake_recorder.py) pushes {type:"voice_ui", state, ...}
// over /ws; this turns it into a status pill, a glowing live-transcript box,
// a countdown bar, and chat4's cue sounds. Everything stays local.

// (Ported from our Riko-build add-on, itself ported from Alex's chat4 extension. Own code.)
let HTTP_URL = '';
export function setVoicePillServer(url) { HTTP_URL = url; }

const SOUNDS = {
  wake: '/sounds/chat4/human turn.mp3',
  send: '/sounds/chat4/send.mp3',
  loading: '/sounds/chat4/loading.mp3',
  ready: '/sounds/chat4/ready.mp3',
};

const LABELS = {
  standby: 'Say "Hey Jarvis"',
  wake: "I'm listening",
  armed: "I'm listening",
  followup: 'Keep talking, or wait',
  listening: 'Listening',
  countdown: 'Sending when the bar runs out',
  thinking: 'Thinking',
  speaking: 'Jarvis is speaking',
  claude: 'Sent to Claude. Waiting for a reply',
  offline: 'Claude isn\'t connected',
};

let root, pill, label, transcript, bar, barFill, soundHint;
const audio = {};
let state = 'offline';
let soundsUnlocked = false;

// iPad (2026-10-21): iOS refuses <audio>.play() without a fresh tap (or while other sound plays), so the wake/send
// dings went silent. Fallback: play them through one Web Audio context that the first tap unlocks.
let sfxCtx = null; const sfxBuf = {}, sfxSrc = {};
function sfxCtxGet() { try { sfxCtx = sfxCtx || new (window.AudioContext || window.webkitAudioContext)(); if (sfxCtx.state !== 'running') sfxCtx.resume(); } catch (e) {} return sfxCtx; }
async function sfxWebAudio(name, loop, volume) {
  const ctx = sfxCtxGet(); if (!ctx) return false;
  try {
    if (!sfxBuf[name]) sfxBuf[name] = await ctx.decodeAudioData(await (await fetch(SOUNDS[name])).arrayBuffer());
    try { sfxSrc[name] && sfxSrc[name].stop(); } catch (e) {}
    const src = ctx.createBufferSource(), g = ctx.createGain();
    g.gain.value = window.jarvisMuted ? 0 : volume; src.buffer = sfxBuf[name]; src.loop = loop;
    src.connect(g); g.connect(ctx.destination); src.start(); sfxSrc[name] = src; return true;
  } catch (e) { return false; }
}
function sfx(name, { loop = false, volume = 0.5 } = {}) {
  const a = audio[name];
  if (!a) return;
  a.loop = loop;
  if (volume > 1) {   // ðŸ”Š louder than 100% (Alex 11/5: "make the wake word sound louder"): Web Audio gain can boost past the file's level
    sfxWebAudio(name, loop, volume).then(ok => { if (!ok) { a.volume = window.jarvisMuted ? 0 : 1; try { a.currentTime = 0; } catch (e) {} a.play().catch(() => {}); } });
    return;
  }
  a.volume = window.jarvisMuted ? 0 : volume;   // ðŸ”‡ per-device mute covers the dings/cues too
  try { a.currentTime = 0; } catch (e) {}
  a.play().catch(async () => { if (!(await sfxWebAudio(name, loop, volume)) && soundHint) soundHint.hidden = false; });
}
function stopSfx(name) {
  const a = audio[name];
  if (a) { a.pause(); try { a.currentTime = 0; } catch (e) {} }
  try { sfxSrc[name] && sfxSrc[name].stop(); } catch (e) {} sfxSrc[name] = null;
}

function setTranscript(text, { glow } = {}) {
  if (text === undefined) return;            // leave as-is
  if (text === null) { /* keep text, just refresh glow */ }
  else if (text === false || text === '') { transcript.textContent = ''; transcript.hidden = true; }
  else { transcript.textContent = text; transcript.hidden = false; }
  if (glow !== undefined) transcript.classList.toggle('wake-word-active', glow);
}

// chat4's showVoiceTurnCountdown / hideVoiceTurnCountdown, with a colour per bar.
function showBar(ms, kind) {
  bar.hidden = false;
  bar.dataset.kind = kind;
  barFill.style.transition = 'none';
  barFill.style.width = '100%';
  requestAnimationFrame(() => requestAnimationFrame(() => {
    barFill.style.transition = `width ${Math.max(0, ms)}ms linear`;
    barFill.style.width = '0%';
  }));
}
function fullBar() {
  bar.hidden = false;
  bar.dataset.kind = 'send';
  barFill.style.transition = 'width 150ms ease-out';
  barFill.style.width = '100%';
}
function hideBar() {
  barFill.style.transition = 'none';
  barFill.style.width = '0%';
  bar.hidden = true;
}

let wakeWordsOn = true;   // gear menu "Wake words"; the talk loop reports it with each standby

function setState(next, text) {
  state = next;
  pill.dataset.state = next;
  if (!text && next === 'standby' && !wakeWordsOn) text = 'Press Select to talk';
  label.textContent = text || LABELS[next] || next;
}

export function handleVoiceUi(msg) {
  if (!root) return;
  if (msg.partial) { if (msg.transcript) setTranscript(msg.transcript, { glow: true }); return; }   // live words only: don't touch the bars
  const s = msg.state;
  switch (s) {
    case 'standby':
      stopSfx('loading');
      hideBar();
      if (msg.wake !== undefined) wakeWordsOn = msg.wake;
      setState('standby');
      setTranscript(false, { glow: false });
      break;
    case 'wake':                      // the moment "Alexa" is heard
      stopSfx('loading');
      sfx('wake', { volume: 2.2 });   // was 0.6: too quiet in his headphones (11/5)
      if (msg.who === 'claude') {
        setState('wake', 'Claude is listening');
        setTranscript('Hey Jarvis heard. Talk to Claude.', { glow: true });
      } else {
        setState('wake');
        setTranscript("Wake word heard. I'm listening.", { glow: true });
      }
      if (msg.ms) showBar(msg.ms, 'start');
      root.classList.remove('pop'); void root.offsetWidth; root.classList.add('pop');
      break;
    case 'followup':
      stopSfx('loading');
      setState('followup');
      setTranscript(false, { glow: true });
      if (msg.ms) showBar(msg.ms, 'start');
      break;
    case 'listening':
      // chat4 feel: while you talk the bar sits full (green); it only drains when you pause.
      fullBar();
      setState('listening');
      setTranscript(msg.transcript ?? null, { glow: true });
      break;
    case 'countdown':
      setState('countdown');
      showBar(msg.ms || 1500, 'send');
      break;
    case 'offline':
      hideBar(); setState('offline'); setTranscript(msg.transcript || null, { glow: false });
      break;
    case 'claude':                    // routed to Claude Code instead of her brain
      hideBar();
      sfx('send', { volume: 0.5 });
      setState('claude');
      setTranscript(msg.transcript ? `To Claude: ${msg.transcript}` : null, { glow: false });
      break;
    case 'thinking':
      hideBar();
      if (state !== 'thinking') {
        sfx('send', { volume: 0.5 });
        sfx('loading', { loop: true, volume: 0.18 });
      }
      setState('thinking');
      setTranscript(msg.transcript || null, { glow: false });
      break;
  }
}

// Mic indicator: a small icon in the right-hand toolbar (green / amber / red) whose
// hover tooltip spells out the status, so the middle of the screen stays clear.
const MIC_TEXT = {
  on: 'Listening for "Hey Jarvis" (echo-cancelled, music OK)',
  waiting: 'Mic: waiting for talk window',
  denied: 'Mic blocked: allow it in the address bar',
  'other-tab': 'Mic in use by another Jarvis tab (refresh to take it back)',
};
let micIcon;
export function setMicStatus(s) {
  if (!micIcon) return;
  micIcon.dataset.state = s;
  micIcon.dataset.tip = `${MIC_TEXT[s] || s} Â· click to talk without the wake word (Esc cancels)`;
  micIcon.setAttribute('aria-label', micIcon.dataset.tip);
}

const ICON_MIC = `<svg class="icon" viewBox="0 0 24 24"><path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2z"/></svg>`;
const ICON_SOUND_OFF = `<svg class="icon" viewBox="0 0 24 24"><path d="M3 9v6h4l5 5V4L7 9H3zm13.59 3L19 9.59 17.59 8.17 15.17 10.6 12.76 8.17 11.34 9.59 13.76 12l-2.42 2.41 1.42 1.42 2.41-2.42 2.42 2.42L19 14.41z"/></svg>`;

// app.js calls this when the last queued clip has finished: back to waiting for a wake word.
export function voiceOverlayIdle() {
  if (!root || state !== 'speaking') return;
  setState('standby');
  setTranscript(false, { glow: false });
}

// app.js calls this when one of her audio clips actually starts playing.
export function voiceOverlaySpeaking(speaker) {
  if (!root) return;
  stopSfx('loading');
  hideBar();
  setState('speaking', speaker === 'claude' ? 'Claude is speaking' : undefined);
  setTranscript(false, { glow: false });
}

export function initVoicePill() {
  root = document.createElement('div');
  root.id = 'voice-overlay';
  root.innerHTML = `
    <div class="voice-status" data-state="offline">
      <span class="voice-status-dot" aria-hidden="true"></span>
      <span class="voice-status-label" role="status" aria-live="polite"></span>
    </div>
    <div class="voice-transcript" role="log" aria-live="polite" hidden></div>
    <div class="voice-turn-progress" role="progressbar" aria-label="Time left" hidden>
      <div class="voice-turn-progress-bar"></div>
    </div>`;
  document.body.appendChild(root);
  pill = root.querySelector('.voice-status');
  label = root.querySelector('.voice-status-label');
  transcript = root.querySelector('.voice-transcript');
  bar = root.querySelector('.voice-turn-progress');
  barFill = root.querySelector('.voice-turn-progress-bar');

  // Status icons live in the right-hand toolbar (under the theme button), not mid-screen.
  micIcon = document.createElement('button');
  micIcon.type = 'button';
  micIcon.className = 'toggle-button status-icon status-mic';
  micIcon.innerHTML = ICON_MIC;
  document.body.appendChild(micIcon);
  setMicStatus('waiting');
  // On-screen push-to-talk (for when the remote isn't around): same as the remote's Select.
  micIcon.addEventListener('click', () => {
    fetch(`${HTTP_URL}/ptt`, { method: 'POST' }).catch(() => {});
    micIcon.classList.remove('pressed'); void micIcon.offsetWidth; micIcon.classList.add('pressed');
  });

  soundHint = document.createElement('button');
  soundHint.type = 'button';
  soundHint.className = 'toggle-button status-icon status-sound';
  soundHint.dataset.tip = 'Beeps are off: click here (or anywhere) to turn them on';
  soundHint.setAttribute('aria-label', soundHint.dataset.tip);
  soundHint.innerHTML = ICON_SOUND_OFF;
  soundHint.hidden = true;
  document.body.appendChild(soundHint);
  for (const [k, url] of Object.entries(SOUNDS)) {
    audio[k] = new Audio(url);
    audio[k].preload = 'auto';
  }
  setState('offline');

  // Browsers block sound until the page is clicked once. Prime the cues on the first click.
  const unlock = () => {
    sfxCtxGet();                       // unlock the Web Audio fallback on every tap (iOS)
    if (soundsUnlocked) return;
    soundsUnlocked = true;
    soundHint.hidden = true;
    for (const a of Object.values(audio)) {
      const v = a.volume; a.volume = 0;
      a.play().then(() => { a.pause(); a.currentTime = 0; a.volume = v; }).catch(() => { a.volume = v; });
    }
  };
  // Esc while she's listening / about to send: throw the turn away, send nothing, back to standby.
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !['wake', 'armed', 'followup', 'listening', 'countdown'].includes(state)) return;
    fetch(`${HTTP_URL}/voice_cancel`, { method: 'POST' }).catch(() => {});
    hideBar();
    setState('standby', 'Cancelled');
    setTranscript(false, { glow: false });
    setTimeout(() => { if (state === 'standby') setState('standby'); }, 1200);
  });

  document.addEventListener('pointerdown', unlock, { capture: true });
  document.addEventListener('keydown', unlock, { capture: true });
  soundHint.addEventListener('click', unlock);
}
