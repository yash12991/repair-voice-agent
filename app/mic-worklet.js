class RepairMicrophone extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = [];
    this.phase = 0;
    this.sum = 0;
    this.n = 0;
  }
  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input) return true;
    const ratio = sampleRate / 16000;
    for (const sample of input) {
      this.sum += sample;
      this.n++;
      this.phase++;
      if (this.phase >= ratio) {
        this.samples.push(this.sum / this.n);
        this.phase -= ratio;
        this.sum = 0;
        this.n = 0;
        if (this.samples.length === 1024) {
          const pcm = new Int16Array(1024);
          let power = 0;
          for (let i = 0; i < 1024; i++) {
            const s = Math.max(-1, Math.min(1, this.samples[i]));
            pcm[i] = s < 0 ? s * 32768 : s * 32767;
            power += s * s;
          }
          this.port.postMessage(
            { pcm: pcm.buffer, level: Math.sqrt(power / 1024) },
            [pcm.buffer]
          );
          this.samples = [];
        }
      }
    }
    return true;
  }
}
registerProcessor('repair-microphone', RepairMicrophone);
