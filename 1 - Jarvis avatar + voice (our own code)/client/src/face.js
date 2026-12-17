// Stage 3: mood faces (happy, sad, angry, surprised, relaxed, sleepy, yawn).
// One face at a time, faded in/out smoothly. A face can hold for a time, or "while talking" (+ a short tail).
// The model has no blink/mouth override rules, so we do it here:
//  - strong faces (happy/relaxed/sleepy/yawn close the eyes a bit) turn blinking down
//  - faces that shape the mouth (happy, surprised, yawn, angry) turn lip-sync shapes down so they don't stack
const FACES = ['happy', 'sad', 'angry', 'surprised', 'relaxed', 'sleepy', 'yawn'];
const BLINK_DAMP = { happy: 0.8, relaxed: 0.6, sleepy: 1, yawn: 1, surprised: 0.5 };
const MOUTH_DAMP = { happy: 0.45, surprised: 0.5, yawn: 0.9, angry: 0.3, sad: 0.2 };
const STRENGTH = { happy: 0.85, sad: 0.8, angry: 0.75, surprised: 0.85, relaxed: 0.8, sleepy: 0.9, yawn: 1 };

export class Face {
  constructor(vrm, isTalking = () => false) {
    this.vrm = vrm; this.isTalking = isTalking;
    this.w = Object.fromEntries(FACES.map((f) => [f, 0]));
    this.current = null; this.until = 0; this.whileTalking = false; this.timers = [];
  }
  // set('happy', { hold: 4000 }) | set('happy', { whileTalking: true }) | set(null) = back to neutral
  set(name, { hold = 4000, delay = 0, whileTalking = false } = {}) {
    if (delay) { this.timers.push(setTimeout(() => this.set(name, { hold, whileTalking }), delay)); return; }
    if (!name || name === 'neutral' || !FACES.includes(name)) { this.current = null; return; }
    this.current = name; this.whileTalking = whileTalking; this.until = performance.now() + hold;
  }
  clear() { this.timers.forEach(clearTimeout); this.timers = []; this.current = null; }
  get blinkScale() { let d = 0; for (const f of FACES) d = Math.max(d, this.w[f] * (BLINK_DAMP[f] || 0)); return 1 - d; }
  get mouthScale() { let d = 0; for (const f of FACES) d = Math.max(d, this.w[f] * (MOUTH_DAMP[f] || 0)); return 1 - d; }

  update(dt) {
    const now = performance.now();
    if (this.current) {
      if (this.whileTalking) { if (this.isTalking()) this.until = now + 1500; else if (now > this.until) this.current = null; }
      else if (now > this.until) this.current = null;
    }
    const em = this.vrm.expressionManager; if (!em) return;
    for (const f of FACES) {
      const target = f === this.current ? STRENGTH[f] : 0;
      this.w[f] += (target - this.w[f]) * Math.min(1, dt * (target > this.w[f] ? 6 : 3));   // in ~0.3 s, out ~0.6 s
      em.setValue(f, this.w[f]);
    }
  }
}
