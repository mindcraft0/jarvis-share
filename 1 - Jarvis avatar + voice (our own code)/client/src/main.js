// Jarvis Avatar: stage 1 (load the VRM, play the idle, keep her alive).
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { initCameraDirector } from './cameraDirector.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { loadMixamoClip } from './mixamo.js';
import { Life } from './life.js';
import { addSeasonHat, addGlasses, dressOutfit } from './outfit/wardrobe.js';
import { Voice } from './voice.js';
import { Face } from './face.js';
import { playFx, FX_KINDS } from './fx.js';
import { initStageLights, stageLight } from './lights.js';
import { initThinkingBubble, setThinking } from './thinking.js';
import { installPoseOverlay, POSES } from './poses.js';
import { setupPad, isHome } from './pad.js';
import { Mic } from './mic.js';
import { handleBreakMessage, setBreakServer } from './break.js';
import { setupControls, ICONS, reloadSqueak } from './controls.js';
import { initThemeToggle } from './theme.js';
import { initVoicePill, handleVoiceUi, setMicStatus, setVoicePillServer, voiceOverlaySpeaking, voiceOverlayIdle } from './voicepill.js';
import './outfit/seasonal.js';
import { VRMAnimationLoaderPlugin, createVRMAnimationClip } from '@pixiv/three-vrm-animation';

const params = new URLSearchParams(location.search);
// 👗 outfits = model files. ?model=office|gym|sundress|v2|current (remembered on this device). 10 PM-6 AM = 'current' (pajamas + nightcap)
const MODELS = { office: '/models/Yuzuki_office.vrm', gym: '/models/Yuzuki_v2_gym2.vrm', sundress: '/models/Yuzuki_v2_sundress.vrm',
  v2: '/models/Yuzuki_v2_base.vrm', current: '/models/Yuzuki.vrm' };
const MODEL_DEFAULT = 'office';
function pickModel() {
  const q = params.get('model');
  if (q && MODELS[q]) { try { localStorage.setItem('jarvis.model', q); } catch {} return q; }
  let m = MODEL_DEFAULT; try { const saved = localStorage.getItem('jarvis.model'); if (MODELS[saved]) m = saved; } catch {}
  const h = new Date().getHours(); if ((h >= 22 || h < 6) && m !== 'current' && m !== 'v2') m = 'current';
  return m;
}
const MODEL_NAME = pickModel(), MODEL = MODELS[MODEL_NAME];
const IDLE = '/animations/mixamo/idle_calm.fbx';
// live Jarvis: page 5173 + server 8100 (the old addresses, so the pad/iPad/alarms just work); test copy: page 5273 + server 8200
const SERVER = params.get('server') || `${location.protocol}//${location.hostname}:${location.port === '5273' ? 8200 : 8100}`;
const capEl = document.getElementById('caption'), tapEl = document.getElementById('tap');
const statusEl = document.getElementById('status');
const status = (s) => { statusEl.textContent = s; console.log('[jarvis]', s); };

// ---- renderer / scene / camera
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });   // see-through: theme + season backdrop show behind her
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
document.body.appendChild(renderer.domElement);
renderer.domElement.style.opacity = '0';   // hidden until she's in her idle pose (no T-pose flash on load)
renderer.domElement.style.transition = 'opacity .5s ease';

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(28, innerWidth / innerHeight, 0.1, 50);
scene.add(camera);
scene.add(new THREE.HemisphereLight(0xffffff, 0x445066, 1.6));
const key = new THREE.DirectionalLight(0xffffff, 1.8); key.position.set(1, 2, 2); scene.add(key);
const rim = new THREE.DirectionalLight(0x9ab8ff, 0.8); rim.position.set(-1.5, 1.5, -2); scene.add(rim);

// framing: "upper" = waist up (default), "full" = whole body, "face" = close-up
const FRAMES = { upper: { y: 1.12, dist: 2.75 }, full: { y: 0.85, dist: 4.2 }, face: { y: 1.42, dist: 0.9 } };
function frame(name = 'upper') {
  const f = FRAMES[name] || FRAMES.upper;
  camera.position.set(0, f.y + 0.03, f.dist); camera.lookAt(0, f.y, 0);
  if (controls) { controls.target.set(0, f.y, 0); controls.update(); }
  director?.rehome();
}
// 🖱 drag = orbit, scroll/pinch = zoom, right-drag = pan (three.js OrbitControls). Our camera director keeps her
// hands + head in frame during big moves and treats wherever you drag the view as the new home shot.
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.dampingFactor = 0.12; controls.maxPolarAngle = Math.PI / 2 + 0.35;
let director = null;
frame(params.get('frame') || 'upper');
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight);
});

// ---- avatar
const J = (window.__jarvis = { ready: false, frame });
let vrm, mixer, life, idleAction, voice, face, current = null;
const clock = new THREE.Clock();

async function loadAvatar() {
  status('loading model…');
  const loader = new GLTFLoader();
  loader.register((p) => new VRMLoaderPlugin(p));
  const gltf = await loader.loadAsync(MODEL, (e) => e.total && status(`loading model… ${Math.round((e.loaded / e.total) * 100)}%`));
  vrm = gltf.userData.vrm;
  VRMUtils.removeUnnecessaryVertices(gltf.scene);
  VRMUtils.combineSkeletons?.(gltf.scene);
  vrm.scene.traverse((o) => { o.frustumCulled = false; });
  if (vrm.meta?.metaVersion === '0') VRMUtils.rotateVRM0(vrm);
  try { addSeasonHat(vrm); addGlasses(vrm); J.outfit = dressOutfit(vrm); } catch (e) { console.warn('[outfit] skipped', e); }
  J.model = MODEL_NAME;
  scene.add(vrm.scene);
  mixer = new THREE.AnimationMixer(vrm.scene);
  life = new Life(vrm, camera);

  status('loading idle…');
  // the idle comes from the (separate, private) reaction pack: without it she stands still, but everything else still works
  let idle; try { idle = await loadMixamoClip(IDLE, vrm, 'idle'); }
  catch (e) { console.warn('[jarvis] no idle animation (run "Get reaction pack.bat"):', e.message); idle = new THREE.AnimationClip('idle', 1, []); }
  idleAction = mixer.clipAction(idle); idleAction.play();
  // settle into the idle pose BEFORE hair physics starts, so the hair doesn't fly up on load
  mixer.update(0); vrm.update(0); vrm.springBoneManager?.reset();
  requestAnimationFrame(() => requestAnimationFrame(() => { renderer.domElement.style.opacity = '1'; }));   // fade in once posed
  voice = new Voice(vrm, { server: SERVER, onCaption: (text, done, secs) => {
    showCaption(text, done, secs);
    J.padCap?.('jarvis', text, !done && !!text);
  } });
  setupPad(J, { voice, frame }); setBreakServer(SERVER);
  setupControls(J, { server: SERVER, frame, camera, renderer, vrm,
    react: (b) => fetch(SERVER + '/react', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...b, hold_ms: 2500 }) }) });
  // toolbar, top to bottom (same order as the old page): hide, CC, gear | theme | talk (mic status) | J | camera | speaker | mic mute
  const bar = J.toolbar;
  initThemeToggle(); const themeBtn = document.querySelector('.toggle-theme'); themeBtn.className = 'tb'; bar.appendChild(themeBtn);
  setVoicePillServer(SERVER); initVoicePill(); J.voicePill = handleVoiceUi; handleVoiceUi({ state: 'standby' });
  for (const el of document.querySelectorAll('.status-mic, .status-sound')) { el.classList.remove('toggle-button'); el.classList.add('tb'); bar.appendChild(el); }
  J.setClaudeDot(J.addClaude()); J.addCamera();
  for (const id of ['muteBtn', 'micBtn']) { const el = document.getElementById(id); if (el) { el.className = 'tb'; bar.appendChild(el); } }
  voice.onClip = (text, on) => { J.onClip(text, on); if (on) voiceOverlaySpeaking('claude'); else setTimeout(() => { if (!voice.playing) voiceOverlayIdle(); }, 600); };
  const mic = (J.mic = new Mic(J, { server: SERVER, ctx: voice.ctx }));
  J.onMicSleep = (asleep) => { mic.asleep = asleep; mic.sync(); };
  voice.onReconnect = () => { if (!params.has('nomic')) setTimeout(() => mic.sync(), 1500); };   // server came back: grab the mic again
  mic.btn.className = 'tb'; J.toolbar.appendChild(mic.btn); mic.paint();
  if (!params.has('nomic')) voice.ctx.addEventListener('statechange', () => voice.unlocked && mic.sync());
  // adapters so the wardrobe's sleepy mode can trigger moves + faces in this system
  window.__avatarMsg = (m) => {
    if (m.type === 'start_mixamo' || m.type === 'start_vrma') play(m.animation_url).catch(console.warn);
    else if (m.type === 'set_expression') face.set(m.expression, { hold: m.hold_ms || 4000, delay: m.delay_ms || 0 });
  };
  installPoseOverlay(vrm);
  initStageLights(scene, camera, renderer, () => vrm.humanoid.getNormalizedBoneNode('head'));
  initThinkingBubble(headScreenPos);
  face = new Face(vrm, () => !!voice.playing);
  voice.face = face; life.face = face;
  voice.onMessageHook = onServerMessage;
  voice.connect();
  const showTap = () => tapEl.classList.toggle('show', !voice.unlocked);
  const unlock = () => voice.unlock().then(showTap);
  addEventListener('pointerdown', unlock); addEventListener('keydown', unlock);
  voice.ctx.onstatechange = showTap; showTap();
  // 🎥 camera: our auto-framing director (?cam=fixed turns it off) + school-safe floor (Alex 10/27): dragging can tilt a bit
  // below eye level, but the camera never drops under her hips. Done as an orbit limit recomputed every frame.
  director = initCameraDirector(camera, controls, vrm);
  { const hips = vrm.humanoid.getNormalizedBoneNode('hips'); const floorY = hips.getWorldPosition(new THREE.Vector3()).y - 0.08;
    J.floorLimit = () => { const d = camera.position.distanceTo(controls.target);
      const c = Math.min(1, Math.max(-1, (floorY - controls.target.y) / Math.max(d, 0.01)));
      controls.maxPolarAngle = Math.max(0.2, Math.min(Math.PI / 2 + 0.5, Math.acos(c))); }; }
  if (params.get('frame')) frame(params.get('frame'));
  J.resetCamera = () => director.reset?.();
  fetch('/sounds/squeak.wav', { method: 'HEAD' }).catch(() => {});   // (warm-up; the first click loads it)
  J.isBusy = () => !!voice.playing || !!current || !!document.getElementById('think-bubble');   // talking, mid-move or thinking
  Object.assign(J, { vrm, mixer, life, voice, face, ready: true, play, controls, director, fx: doFx, light: stageLight, think: setThinking, sfx: playSfx, FX_KINDS, POSES: Object.keys(POSES) });
  status('ready');
  setTimeout(() => (statusEl.style.opacity = 0), 1500);
}

// ---- moves: Mixamo .fbx or .vrma, by name ('Waving') or url ('/animations/vrma/Spin.vrma')
const vrmaLoader = new GLTFLoader(); vrmaLoader.register((p) => new VRMAnimationLoaderPlugin(p));
const clipCache = new Map();
async function loadClip(urlOrName) {
  const url = urlOrName.startsWith('/') ? urlOrName : `/animations/mixamo/${urlOrName}.fbx`;
  if (clipCache.has(url)) return clipCache.get(url);
  let clip;
  if (url.endsWith('.vrma')) {
    const gltf = await vrmaLoader.loadAsync(encodeURI(url));
    const anim = gltf.userData.vrmAnimations?.[0]; if (!anim) throw new Error('no animation in ' + url);
    clip = createVRMAnimationClip(anim, vrm); clip.name = url;
  } else clip = await loadMixamoClip(encodeURI(url), vrm, url);
  clipCache.set(url, clip); return clip;
}

// play a move once (or looping), then fade back to the idle
async function play(urlOrName, { loop = false, fade = 0.35 } = {}) {
  const clip = await loadClip(urlOrName);
  const a = mixer.clipAction(clip);
  const from = current && current.isRunning() ? current : idleAction;
  a.reset(); a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity); a.clampWhenFinished = true;
  a.play(); if (from !== a) a.crossFadeFrom(from, fade, false);
  current = a;
  if (!loop) {
    const done = (e) => {
      if (e.action !== a) return;
      mixer.removeEventListener('finished', done);
      if (current !== a) return;              // another move already took over
      current = null; idleAction.reset().play(); idleAction.crossFadeFrom(a, fade, false);
    };
    mixer.addEventListener('finished', done);
  }
  return clip.duration;
}

// ---- captions: words appear one by one across the clip, weighted by word length (own timing code)
let capTimers = [];
function showCaption(text, done, secs) {
  capTimers.forEach(clearTimeout); capTimers = [];
  const on = !done && !!text && !params.has('nocaps') && J.captionsOn !== false;
  capEl.classList.toggle('show', on);
  if (!on) return;
  const words = text.split(/\s+/).filter(Boolean);
  capEl.innerHTML = words.map((w) => `<span class="w">${w.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]))}</span>`).join(' ');
  const spans = [...capEl.querySelectorAll('.w')];
  const weight = words.map((w) => 1 + w.length * 0.35), total = weight.reduce((x, y) => x + y, 0);
  const span = Math.max(0.3, (secs || words.length * 0.32) * 0.9) * 1000;   // finish just before the clip ends
  let acc = 0;
  spans.forEach((el, i) => { capTimers.push(setTimeout(() => el.classList.add('on'), (acc / total) * span)); acc += weight[i]; });
}

// ---- where her head is on screen (for pop-up effects + the thinking bubble)
const _hv = new THREE.Vector3(), _hv2 = new THREE.Vector3();
function headScreenPos() {
  const head = vrm?.humanoid.getNormalizedBoneNode('head'); if (!head) return null;
  head.getWorldPosition(_hv); _hv.y += 0.08;
  _hv2.copy(_hv); _hv2.y += 0.2;
  const a = _hv.project(camera), b = _hv2.project(camera);
  const x = (a.x + 1) / 2 * innerWidth, y = (1 - a.y) / 2 * innerHeight;
  const scale = Math.max(0.5, Math.min(2.2, Math.abs((b.y - a.y) / 2 * innerHeight) / 60));
  return { x, y, scale };
}

// ---- sound effects (same mute switch as her voice, but NOT through lip sync)
const sfxCache = new Map();
async function playSfx({ url, volume = 0.3, delay_ms = 0, max_ms = 0 }) {
  if (!voice?.unlocked) return;
  const ctx = voice.ctx;
  let buf = sfxCache.get(url);
  if (!buf) { const r = await fetch(encodeURI(url)); if (!r.ok) return console.warn('[sfx] missing', url); buf = await ctx.decodeAudioData(await r.arrayBuffer()); sfxCache.set(url, buf); }
  const src = ctx.createBufferSource(), g = ctx.createGain();
  src.buffer = buf; g.gain.value = volume; src.connect(g).connect(voice.gain);
  const t = ctx.currentTime + delay_ms / 1000; src.start(t);
  if (max_ms) { const end = t + max_ms / 1000; g.gain.setValueAtTime(volume, end - 0.4); g.gain.linearRampToValueAtTime(0, end); src.stop(end + 0.05); }
}

function doFx(kind) {
  if (!kind) return;
  if (kind.startsWith('pose:')) {                       // pose:heart_hands[:seconds]
    const [, name, hold] = kind.split(':');
    const expr = window.jarvisPose?.(name, hold ? { hold: Number(hold) } : {});
    if (expr) face.set(expr, { hold: ((Number(hold) || POSES[name]?.hold || 2) + 1) * 1000 });
  } else playFx(kind, headScreenPos());
}

// ---- low power: after 5 min with no PC input, render ~8 fps at lower resolution (saves the GPU); any message or input wakes it
let lowPowerUntil = 0;
function setLowPower(on) {
  J.lowPower = on; renderer.setPixelRatio(on ? 1 : Math.min(devicePixelRatio, 2)); renderer.setSize(innerWidth, innerHeight);
}

// ---- server messages that drive moves + faces
function onServerMessage(m) {
  if (J.lowPower && ['speak', 'react', 'thinking', 'mouth'].includes(m.type) && !m.idle) setLowPower(false);   // wake up for anything real
  if (m.type === 'speak' && m.tags && (m.tags.emote_url || m.tags.expr)) {   // per sentence (12/17: was first sentence only)
    if (m.tags.emote_url) play(m.tags.emote_url).catch((e) => console.warn(e));
    if (m.tags.expr) face.set(m.tags.expr, { whileTalking: true });
  } else if (m.type === 'react') {
    if (m.idle && (current || J.lowPower)) return;   // idle fidgets never interrupt a real move
    if (m.emote_url) play(m.emote_url).catch((e) => console.warn(e));
    if (m.expr === 'yawn') { face.set('sleepy', { hold: 3700 }); face.set('yawn', { hold: m.hold_ms || 3800, delay: 3600 }); }
    else if (m.expr) face.set(m.expr, { hold: m.hold_ms || 4000 });
    doFx(m.fx);
    if (m.light) stageLight(m.light, m.light_ms || 4000);
    for (const snd of m.sounds || []) playSfx({ ...snd, volume: m.volume ?? 0.3 }).catch(console.warn);
    J.lastReact = m;
  } else if (m.type === 'thinking') {
    setThinking(!!m.on);
  } else if (m.type === 'device_mode') {
    J.applyDeviceMode?.(m);
    if (J.mic) { J.mic.deviceOn = J.pad.mic; if (!params.has('nomic')) J.mic.sync(); }
  } else if (m.type === 'voice_ui') {
    if (m.state === 'barge') voice.stop();
    handleVoiceUi(m);
    if (J.lowPower) setLowPower(false);
    J.mic?.show(m);
  } else if (m.type === 'mouth') {
    if (m.ms) voice.flap(m.ms, m.beats);
    if (m.file && !isHome && !J.pad.muted) playSfx({ url: `${SERVER}/anki_media/${encodeURIComponent(m.file)}`, volume: 1 }).catch(() => {});   // iPad plays the Anki word itself
  } else if (m.type === 'low_power') {
    setLowPower(!!m.on);
  } else if (m.type === 'squeak_updated') {
    reloadSqueak();
  } else if (m.type === 'settings') {
    J.settings = m;
  } else if (m.type.startsWith('break_')) {
    handleBreakMessage(m);
  } else if (m.type === 'sfx') {
    playSfx(m).catch(console.warn);
  } else if (m.type === 'stop') {
    face.set(null); setThinking(false);
  }
}

function tick(now) {
  requestAnimationFrame(tick);
  if (J.lowPower && now < lowPowerUntil) return; if (J.lowPower) lowPowerUntil = now + 120;   // ~8 fps
  const dt = Math.min(clock.getDelta(), 0.1);
  if (vrm) { mixer.update(dt); window.__poseOverlay?.(dt); life.update(dt); face?.update(dt); voice?.update(dt); window.__preVrmUpdate?.(dt); vrm.update(dt); J.floorLimit?.(); director?.update(dt); controls.update(); }
  renderer.render(scene, camera);
  if (J.pad) J.pad.frames++;
}
tick();
loadAvatar().catch((e) => { status('ERROR: ' + e.message); console.error(e); renderer.domElement.style.opacity = '1'; });
if (params.get('anim')) addEventListener('load', () => setTimeout(() => J.ready && J.play(params.get('anim')), 2500));
