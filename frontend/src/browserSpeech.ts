import type { Locale } from "./types";

export const browserSpeech = Boolean(import.meta.env.VITE_BROWSER_SPEECH);
const languages = { "en-IN": "english", "hi-IN": "hindi", "mr-IN": "marathi" };
let worker: Worker | undefined;

export function transcribeInBrowser(
  samples: Float32Array, locale: Locale, signal: AbortSignal, phase: (value: string) => void,
): Promise<string> {
  signal.throwIfAborted();
  if (!samples.some(x => Math.abs(x) > 0.003)) {
    return Promise.reject(new Error("No speech detected. Please repeat."));
  }
  worker ??= new Worker("/whisper-worker.js", { type: "module" });
  const activeWorker = worker;
  return new Promise((resolve, reject) => {
    function cleanup() {
      signal.removeEventListener("abort", cancel);
      activeWorker.onmessage = null;
      activeWorker.onerror = null;
    }
    function fail(error: Error) {
      cleanup();
      activeWorker.terminate();
      worker = undefined;
      reject(error);
    }
    function cancel() {
      fail(new DOMException("Cancelled", "AbortError"));
    }
    signal.addEventListener("abort", cancel, { once: true });
    activeWorker.onerror = () => fail(new Error("Could not load browser speech recognition. Check your connection or type the command."));
    activeWorker.onmessage = ({ data }) => {
      if (data.phase) return phase(data.phase);
      if (data.error) return fail(new Error(data.error));
      cleanup();
      if (data.text && data.text.length <= 800) resolve(data.text);
      else reject(new Error("Please repeat a short, clear workshop command."));
    };
    activeWorker.postMessage({ samples, language: languages[locale] }, [samples.buffer]);
  });
}
