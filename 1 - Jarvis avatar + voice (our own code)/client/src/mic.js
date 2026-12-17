// Stage 5c: stream the mic to the server's "Hey Jarvis" listener, and show what it's doing.
// Streams only while: this device is "on" (follow-me), the 🎙 button isn't muted, and the pad's music mode isn't sleeping it.
import { ICONS } from './controls.js';
import { setMicStatus } from './voicepill.js';

export class Mic {
  constructor(J, { server, ctx }) {
    this.J = J; this.server = server; this.ctx = ctx;
    this.userMuted = (() => { try { return localStorage.getItem('jarvis.micMuted') === '1'; } catch { return false; } })();
    this.deviceOn = true; this.asleep = false; this.ws = null; this.node = null; this.stream = null;
    this.btn = document.createElement('button'); this.btn.id = 'micBtn'; this.btn.type = 'button';
    this.btn.onclick = (e) => { e.stopPropagation(); this.userMuted = !this.userMuted;
      try { localStorage.setItem('jarvis.micMuted', this.userMuted ? '1' : '0'); } catch {} this.sync(); };
    document.body.appendChild(this.btn); this.paint();
  }
  get wanted() { return this.deviceOn && !this.userMuted && !this.asleep && !new URLSearchParams(location.search).has('nomic'); }
  paint() {
    this.btn.innerHTML = this.asleep ? ICONS.sleep : this.userMuted || !this.deviceOn ? ICONS.micDevOff : ICONS.micDev;
    this.btn.classList.toggle('off', this.userMuted || !this.deviceOn);
    setMicStatus(this.ws ? 'on' : this.userMuted || !this.deviceOn || this.asleep ? 'waiting' : 'waiting');
    this.btn.title = this.asleep ? 'Music mode: mic asleep' : this.userMuted ? 'Mic muted on this device (tap to unmute)' : !this.deviceOn ? 'Mic is on the other device (follow-me)' : 'Listening for "Hey Jarvis" (tap to mute)';
  }
  async sync() {
    this.paint();
    if (this.wanted && !this.ws) await this.start().catch((e) => {
      console.warn('[mic]', e); this.stop();
      try { new Image().src = `${location.protocol}//${location.hostname}${location.port === '5173' && location.hostname === '127.0.0.1' ? ':8130' : ''}/api/beacon?m=${encodeURIComponent('mic start failed: ' + (e && (e.name || e.message) || e))}`; } catch {}
      clearTimeout(this.retry); this.retry = setTimeout(() => this.sync(), 5000);   // keep trying (server restarting, device busy...)
    });
    else if (!this.wanted && this.ws) this.stop();
  }
  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    await this.ctx.audioWorklet.addModule('/mic-worklet.js');
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.node = new AudioWorkletNode(this.ctx, 'mic-chunker');
    const sink = this.ctx.createGain(); sink.gain.value = 0;               // keep the graph running, but silent
    src.connect(this.node).connect(sink).connect(this.ctx.destination);
    const ws = (this.ws = new WebSocket(this.server.replace(/^http/, 'ws') + '/mic'));
    ws.binaryType = 'arraybuffer';
    this.node.port.onmessage = (e) => { if (ws.readyState === 1) ws.send(e.data); };
    ws.onopen = () => { setMicStatus('on'); };
    ws.onclose = () => { if (this.ws === ws) { this.stop(); clearTimeout(this.retry); this.retry = setTimeout(() => this.sync(), 3000); } };
  }
  stop() {
    try { this.ws?.close(); } catch {} this.ws = null;
    try { this.node?.disconnect(); } catch {} this.node = null;
    this.stream?.getTracks().forEach((t) => t.stop()); this.stream = null;
  }
  pushToTalk() { if (this.ws?.readyState === 1) this.ws.send(JSON.stringify({ ptt: true })); }
  // voice_ui messages from the server
  show(m) {   // the pill itself is drawn by voicepill.js (handleVoiceUi); here: captions for the pad
    this.J.padCap?.('you', m.transcript || (m.state === 'listening' ? '…' : ''), m.state === 'listening' || !!m.transcript);
  }
}
