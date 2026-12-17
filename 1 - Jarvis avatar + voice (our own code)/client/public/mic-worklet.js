// Turns the mic into 16 kHz mono int16 chunks of 1280 samples (80 ms) for the "Hey Jarvis" listener.
class MicChunker extends AudioWorkletProcessor {
  constructor() { super(); this.ratio = sampleRate / 16000; this.acc = 0; this.out = new Int16Array(1280); this.n = 0; }
  process(inputs) {
    const ch = inputs[0][0]; if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      this.acc += 1; if (this.acc < this.ratio) continue; this.acc -= this.ratio;     // simple decimation (the browser already low-passes voice)
      const v = Math.max(-1, Math.min(1, ch[i])); this.out[this.n++] = v < 0 ? v * 0x8000 : v * 0x7fff;
      if (this.n === this.out.length) { this.port.postMessage(this.out.buffer.slice(0)); this.n = 0; }
    }
    return true;
  }
}
registerProcessor('mic-chunker', MicChunker);
