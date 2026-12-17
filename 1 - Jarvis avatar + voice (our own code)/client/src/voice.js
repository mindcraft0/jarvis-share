// Stage 2: talk to the server, play her speech in order, move her mouth from the audio, show captions.
//
// Lip sync (our own method): every frame we read the voice through an AnalyserNode.
//  - loudness (RMS) -> how open the mouth is
//  - brightness (spectral centroid) -> which vowel shape: bright = "ee"/"ih", dark = "ou"/"oh", middle = "aa"
// Shapes are smoothed (fast open, slower close) so the mouth doesn't flicker.

const VOWELS = ['aa', 'ih', 'ou', 'ee', 'oh'];

export class Voice {
  constructor(vrm, { server, onCaption } = {}) {
    this.vrm = vrm;
    this.server = server;
    this.onCaption = onCaption || (() => {});
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 1024; this.analyser.smoothingTimeConstant = 0.5;
    this.gain = this.ctx.createGain();
    this.analyser.connect(this.gain).connect(this.ctx.destination);
    this.time = new Float32Array(this.analyser.fftSize);
    this.freq = new Uint8Array(this.analyser.frequencyBinCount);
    this.mouth = Object.fromEntries(VOWELS.map((v) => [v, 0]));
    this.queue = []; this.playing = null; this.loading = new Map();
    this.muted = false; this.log = [];
    this.cMean = 1800; this.cVar = 180 * 180;   // running brightness average/variance: adapts to any voice
  }

  get unlocked() { return this.ctx.state === 'running'; }
  unlock() { return this.ctx.resume(); }

  // ---- server connection (reconnects by itself)
  connect() {
    const url = this.server.replace(/^http/, 'ws') + '/ws';
    const ws = (this.ws = new WebSocket(url));
    ws.onopen = () => { this.connected = true; console.log('[voice] connected', url); this.onReconnect?.(); };
    ws.onclose = () => { this.connected = false; setTimeout(() => this.connect(), 2000); };
    ws.onmessage = (e) => this.onMessage(JSON.parse(e.data));
  }

  onMessage(m) {
    this.log.push({ t: Date.now(), type: m.type, seq: m.seq, text: m.text });
    if (this.log.length > 50) this.log.shift();
    if (m.type === 'speak') {
      // start downloading right away so the next sentence is ready when this one ends
      this.loading.set(m.url, this.fetchClip(m.url));
      if (m.ack) { const i = this.queue.findIndex((q) => !q.ack); this.queue.splice(i < 0 ? this.queue.length : i, 0, m); }   // acks go first
      else this.queue.push(m);
      if (!this.playing) this.playNext();
    } else if (m.type === 'stop') {
      this.stop();
    }
    this.onMessageHook?.(m);
  }

  async fetchClip(url) {
    const res = await fetch(this.server + url);
    return this.ctx.decodeAudioData(await res.arrayBuffer());
  }

  async playNext() {
    const m = this.queue.shift();
    if (!m) { this.playing = null; this.onCaption('', true); return; }
    this.playing = m;
    let buf;
    try { buf = await (this.loading.get(m.url) || this.fetchClip(m.url)); }
    catch (e) { console.warn('[voice] clip failed', e); this.loading.delete(m.url); return this.playNext(); }
    this.loading.delete(m.url);
    if (this.playing !== m) return;           // stopped while loading
    const src = (this.src = this.ctx.createBufferSource());
    src.buffer = buf; src.connect(this.analyser);
    this.onCaption(m.text, false, buf.duration); this.onClip?.(m.text, true); window.jarvisCountCue?.(m.text);
    src.onended = () => { this.onClip?.(m.text, false); if (this.src === src) { this.src = null; this.playNext(); } };
    src.start();
  }

  stop() {
    this.queue = []; this.loading.clear(); this.playing = null;
    if (this.src) { const s = this.src; this.src = null; try { s.stop(); } catch {} }
    this.onCaption('', true);
  }

  // flap the mouth for `ms` without our own audio (the pad plays the sound): one open-close per beat (syllable)
  flap(ms, beats) {
    if (!ms) { this.flapUntil = 0; return; }
    const now = performance.now();
    this.flapStart = now; this.flapUntil = now + ms; this.flapBeats = Math.max(1, beats || Math.round(ms / 220));
  }

  setMuted(on) { this.muted = on; this.gain.gain.value = on ? 0 : 1; }

  // ---- called every frame, AFTER animations, BEFORE vrm.update
  update(dt) {
    const em = this.vrm.expressionManager; if (!em) return;
    let open = 0, vowel = 'aa';
    const now = performance.now();
    if (!this.src && this.flapUntil > now) {        // pad read-aloud: syllable-timed flap, cycling vowel shapes
      const u = (now - this.flapStart) / (this.flapUntil - this.flapStart), b = u * this.flapBeats;
      open = 0.75 * Math.sin(Math.PI * (b % 1)) ** 0.8;
      vowel = ['aa', 'oh', 'ih', 'ee', 'ou'][Math.floor(b) % 5];
    }
    if (this.src) {
      this.analyser.getFloatTimeDomainData(this.time);
      let sum = 0; for (const s of this.time) sum += s * s;
      const rms = Math.sqrt(sum / this.time.length);
      open = Math.min(1, Math.max(0, (rms - 0.012) / 0.1));
      if (open > 0.05) {
        this.analyser.getByteFrequencyData(this.freq);
        const hz = this.ctx.sampleRate / 2 / this.freq.length;
        let w = 0, ws = 0;
        for (let i = Math.floor(200 / hz); i < Math.min(this.freq.length, 4000 / hz); i++) { w += this.freq[i]; ws += this.freq[i] * i * hz; }
        const c = w ? ws / w : this.cMean;
        // learn this voice's normal brightness, then pick the vowel by how far above/below normal it is
        const k = Math.min(1, dt * 0.5);
        this.cMean += (c - this.cMean) * k; this.cVar += ((c - this.cMean) ** 2 - this.cVar) * k;
        const z = (c - this.cMean) / Math.max(60, Math.sqrt(this.cVar));
        vowel = z > 0.9 ? 'ee' : z > 0.3 ? 'ih' : z < -0.9 ? 'ou' : z < -0.3 ? 'oh' : 'aa';
      }
    }
    for (const v of VOWELS) {
      const target = v === vowel ? open : 0;
      const rate = target > this.mouth[v] ? 30 : 14;        // open fast, close a bit slower
      this.mouth[v] += (target - this.mouth[v]) * Math.min(1, dt * rate);
      em.setValue(v, this.mouth[v] * (v === 'aa' ? 0.85 : 0.7) * (this.face ? this.face.mouthScale : 1));
    }
  }
}
