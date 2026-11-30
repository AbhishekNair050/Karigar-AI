import { env, pipeline } from "https://cdn.jsdelivr.net/npm/@xenova/transformers@2.17.2/dist/transformers.min.js";

env.allowLocalModels = false;
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.proxy = false;

let recognizer;
self.onmessage = async ({ data }) => {
  try {
    if (!recognizer) {
      self.postMessage({ phase: "Loading voice model" });
      recognizer = await pipeline("automatic-speech-recognition", "Xenova/whisper-tiny", {
        quantized: true,
      });
    }
    self.postMessage({ phase: "Transcribing" });
    const result = await recognizer(data.samples, {
      language: data.language, task: "transcribe", chunk_length_s: 30, stride_length_s: 5,
    });
    self.postMessage({ text: result.text.trim() });
  } catch {
    self.postMessage({ error: "Browser transcription failed. Check your connection for the first model download, then retry or type the command." });
  }
};
