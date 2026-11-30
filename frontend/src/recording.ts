function resample(chunks: Float32Array[], rate: number) {
  const count = chunks.reduce((total, chunk) => total + chunk.length, 0);
  const samples = new Float32Array(count);
  let offset = 0;
  for (const chunk of chunks) {
    samples.set(chunk, offset);
    offset += chunk.length;
  }
  const target = 16000;
  const length = Math.floor(count * target / rate);
  const output = new Float32Array(length);
  for (let i = 0; i < length; i++) {
    const start = Math.floor(i * rate / target);
    const end = Math.max(start + 1, Math.floor((i + 1) * rate / target));
    let sum = 0;
    for (let n = start; n < end; n++) sum += samples[n];
    output[i] = sum / (end - start);
  }
  return output;
}

export function wav(samples: Float32Array) {
  const length = samples.length;
  const target = 16000;
  const bytes = new DataView(new ArrayBuffer(44 + length * 2));
  function label(at: number, value: string) {
    Array.from(value).forEach((c, i) => bytes.setUint8(at + i, c.charCodeAt(0)));
  }
  label(0, "RIFF");
  bytes.setUint32(4, 36 + length * 2, true);
  label(8, "WAVEfmt ");
  bytes.setUint32(16, 16, true);
  bytes.setUint16(20, 1, true);
  bytes.setUint16(22, 1, true);
  bytes.setUint32(24, target, true);
  bytes.setUint32(28, target * 2, true);
  bytes.setUint16(32, 2, true);
  bytes.setUint16(34, 16, true);
  label(36, "data");
  bytes.setUint32(40, length * 2, true);
  samples.forEach((x, i) => bytes.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true));
  return new Blob([bytes.buffer], { type: "audio/wav" });
}

export async function recordCommand(signal: AbortSignal, onReady: (finish: () => void) => void) {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
  });
  let context: AudioContext | undefined;
  try {
    signal.throwIfAborted();
    context = new AudioContext();
    await context.resume();
    signal.throwIfAborted();
    await context.audioWorklet.addModule("/voice-processor.js");
    signal.throwIfAborted();
    const source = context.createMediaStreamSource(stream);
    const destination = context.destination;
    const recorder = new AudioWorkletNode(context, "workshop-microphone");
    const chunks: Float32Array[] = [];
    await new Promise<void>((resolve, reject) => {
      let lastSpeech = 0;
      const finish = () => {
        clearTimeout(timeout);
        signal.removeEventListener("abort", cancel);
        recorder.port.onmessage = null;
        resolve();
      };
      const cancel = () => {
        reject(new DOMException("Cancelled", "AbortError"));
        finish();
      };
      const timeout = setTimeout(finish, 30000);
      signal.addEventListener("abort", cancel, { once: true });
      recorder.port.onmessage = ({ data }: MessageEvent<Float32Array>) => {
        chunks.push(data);
        const rms = Math.sqrt(data.reduce((sum, x) => sum + x * x, 0) / data.length);
        if (rms > 0.014) lastSpeech = performance.now();
        if (lastSpeech && performance.now() - lastSpeech > 1800) finish();
      };
      source.connect(recorder);
      recorder.connect(destination); // Processor output is silent.
      onReady(finish);
    });
    return resample(chunks, context.sampleRate);
  } finally {
    stream.getTracks().forEach((track) => track.stop());
    await context?.close();
  }
}
