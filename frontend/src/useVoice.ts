import { useEffect, useRef, useState } from "react";
import { recordCommand, wav } from "./recording";
import { browserSpeech, transcribeInBrowser } from "./browserSpeech";
import {
  api,
  apiUrl,
  type Card,
  type Locale,
  type Pair,
  type Pending,
  type Reply,
} from "./types";

function requestId() {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join(
    "",
  );
  return [
    hex.slice(0, 8),
    hex.slice(8, 12),
    hex.slice(12, 16),
    hex.slice(16, 20),
    hex.slice(20),
  ].join("-");
}
const session = localStorage.getItem("karigar-session") || requestId();
localStorage.setItem("karigar-session", session);

export function useVoice(locale: Locale, refresh: () => Promise<void>) {
  const [history, setHistory] = useState<Pair[]>([]),
    [pending, setPending] = useState<Pending | null>(null),
    [card, setCard] = useState<Card | null>(null);
  const [phase, setPhase] = useState("Idle"),
    [error, setError] = useState(""),
    [live, setLive] = useState(""),
    [ready, setReady] = useState(false);
  const [hands, setHands] = useState(localStorage.getItem("hands") === "true"),
    [spoken, setSpoken] = useState(localStorage.getItem("spoken") !== "false");
  const active = useRef(false),
    busy = useRef(false),
    cycle = useRef(0),
    startRef = useRef(() => {}),
    handsRef = useRef(hands);
  const capture = useRef<AbortController | null>(null);
  const finishRecording = useRef<(() => void) | null>(null);
  const available = !!navigator.mediaDevices?.getUserMedia && "AudioWorkletNode" in window;
  const uncertain = useRef<{
    text: string;
    id: string;
    token: string | null;
  } | null>(null);
  handsRef.current = hands;
  async function restore() {
    const data = await api<{ history: Pair[]; pending: Pending | null }>(
      "session/" + session,
    );
    setHistory(data.history);
    setPending(data.pending);
    setCard(data.pending?.data || null);
    setReady(true);
  }
  useEffect(() => {
    restore().catch(() =>
      setError("Session unavailable. Reconnect and reload."),
    );
    const onVisibility = () => {
      if (document.hidden) stop();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      stop();
    };
  }, []);
  function stop() {
    capture.current?.abort();
    capture.current = null;
    finishRecording.current = null;
    active.current = false;
    cycle.current++;
    window.speechSynthesis?.cancel();
    setPhase(busy.current ? "Processing" : "Idle");
    setLive("");
  }
  function listen() {
    if (busy.current || !ready) return;
    stop();
    active.current = true;
    setError("");
    if (!available) {
      stop();
      setError("Microphone unavailable. Open on localhost or HTTPS, or use the text input.");
      return;
    }
    void recordAndTranscribe();
  }
  async function recordAndTranscribe() {
    const controller = new AbortController();
    capture.current = controller;
    setPhase("Opening microphone");
    try {
      const samples = await recordCommand(controller.signal, (finish) => {
        finishRecording.current = finish;
        setPhase("Listening");
      });
      controller.signal.throwIfAborted();
      finishRecording.current = null;
      setPhase("Transcribing");
      if (browserSpeech) {
        const text = await transcribeInBrowser(samples, locale, controller.signal, setPhase);
        controller.signal.throwIfAborted();
        await send(text, true);
        return;
      }
      const response = await fetch(apiUrl("transcribe?locale=" + locale), {
        method: "POST", body: wav(samples), signal: controller.signal,
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Transcription failed. Please repeat.");
      }
      controller.signal.throwIfAborted();
      await send(result.text, true);
    } catch (e) {
      if (!controller.signal.aborted) {
        stop();
        const detail = e instanceof Error ? e.message : "Please try again.";
        setError(e instanceof DOMException && e.name === "NotAllowedError"
          ? "Microphone permission denied. Allow microphone access in your browser." : detail);
      }
    } finally {
      if (capture.current === controller) capture.current = null;
    }
  }
  startRef.current = listen;
  async function send(t: string, fromMic = false) {
    if (!t.trim() || busy.current || !ready) return;
    if (!fromMic) stop();
    const ticket = cycle.current;
    setError("");
    setPhase("Processing");
    setLive(t);
    busy.current = true;
    const last = uncertain.current;
    const req =
      last && last.text === t
        ? last
        : { text: t, id: requestId(), token: pending?.token || null };
    uncertain.current = req;
    try {
      const res = await api<Reply>("command", "POST", {
        session_id: session,
        request_id: req.id,
        text: t,
        token: req.token,
        locale,
      });
      uncertain.current = null;
      setPending(res.pending);
      setCard(res.card);
      setHistory((h) => [...h, { user: t, assistant: res.message }]);
      setLive("");
      if (res.saved)
        await refresh().catch(() =>
          setError("Saved. Reload to refresh workshop figures."),
        );
      busy.current = false;
      const finish = () => {
        if (ticket !== cycle.current) return;
        setPhase("Idle");
        if (fromMic && handsRef.current && active.current)
          setTimeout(() => {
            if (
              ticket === cycle.current &&
              active.current &&
              handsRef.current &&
              !document.hidden
            )
              startRef.current();
          }, 350);
      };
      if (ticket === cycle.current && spoken && "speechSynthesis" in window) {
        const u = new SpeechSynthesisUtterance(res.message);
        u.lang = locale;
        u.onend = finish;
        u.onerror = () => {
          if (ticket !== cycle.current) return;
          active.current = false;
          finish();
          setError("Speech playback unavailable. Read the response below.");
        };
        setPhase("Speaking");
        window.speechSynthesis.speak(u);
      } else finish();
      return true;
    } catch {
      active.current = false;
      setError(
        "Connection lost. Save status is unknown. Retry the same text to retrieve the result.",
      );
      setPhase("Idle");
    } finally {
      busy.current = false;
      if (ticket !== cycle.current) setPhase("Idle");
    }
  }
  return {
    history,
    pending,
    card,
    phase,
    error,
    live,
    hands,
    spoken,
    available,
    finishOrStop: () => finishRecording.current ? finishRecording.current() : stop(),
    ready,
    listen,
    stop,
    send,
    restore,
    setHands: (v: boolean) => {
      setHands(v);
      localStorage.setItem("hands", String(v));
    },
    setSpoken: (v: boolean) => {
      setSpoken(v);
      localStorage.setItem("spoken", String(v));
      if (!v) stop();
    },
  };
}
