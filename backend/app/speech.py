"""CPU speech recognition for short PCM recordings from the workshop UI."""

import io
import logging
import os
import wave
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from functools import lru_cache
from pathlib import Path
from threading import Lock

MODEL_DIR = Path(
    os.environ.get(
        "WHISPER_MODEL_DIR",
        Path(__file__).resolve().parents[2] / "data" / "whisper-base",
    )
)
MODEL_FILES = ("model.bin", "tokenizer.json", "config.json", "vocabulary.txt")
_inference_lock = Lock()
_worker = None
logger = logging.getLogger(__name__)


class SpeechUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def model():
    if not all((MODEL_DIR / name).is_file() for name in MODEL_FILES):
        raise SpeechUnavailable(
            "Local Whisper model is missing. Run setup.bat on the workshop computer."
        )
    try:
        from faster_whisper import WhisperModel
    except (ImportError, OSError) as exc:
        logger.exception("Could not import faster-whisper")
        raise SpeechUnavailable(
            "The local speech runtime is unavailable. Run setup.bat on the workshop computer."
        ) from exc
    try:
        return WhisperModel(
            str(MODEL_DIR), device="cpu", compute_type="int8", local_files_only=True
        )
    except (ImportError, RuntimeError, OSError, ValueError) as exc:
        logger.exception("Could not load local Whisper model")
        raise SpeechUnavailable(
            "Local Whisper could not load. Run setup.bat and restart KarigarAI."
        ) from exc


def _recognize(audio, locale):
    with io.BytesIO(audio) as stream:
        try:
            with wave.open(stream) as wav:
                rate = wav.getframerate()
                frames = wav.getnframes()
                if (
                    wav.getnchannels() != 1
                    or wav.getsampwidth() != 2
                    or not 8000 <= rate <= 48000
                    or not 0 < frames <= rate * 32
                ):
                    raise ValueError("Please record a short mono microphone clip.")
                pcm = wav.readframes(frames)
                if len(pcm) != frames * 2:
                    raise ValueError("Incomplete microphone recording.")
        except (wave.Error, EOFError) as exc:
            raise ValueError(
                "Invalid recording. Please try the microphone again."
            ) from exc
        stream.seek(0)
        import numpy as np

        # Ignore quiet recordings without loading another native speech engine.
        frame_size = rate // 50
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
        blocks = samples[: len(samples) // frame_size * frame_size].reshape(
            -1, frame_size
        )
        if not np.any(np.mean(blocks * blocks, axis=1) > 80**2):
            return ""
        recognizer = model()
        try:
            segments, _ = recognizer.transcribe(
                stream,
                language=locale.split("-")[0],
                task="transcribe",
                beam_size=3,
                vad_filter=False,
                condition_on_previous_text=False,
            )
            return " ".join(s.text.strip() for s in segments if s.text.strip())
        except (RuntimeError, OSError) as exc:
            logger.exception("Local speech recognition failed")
            raise SpeechUnavailable(
                "Local speech recognition failed. Please try again."
            ) from exc


def _initialize_worker():
    if os.name == "nt":
        import ctypes

        # Let the parent handle a native fault instead of showing a blocking dialog.
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)


def transcribe(audio, locale):
    global _worker
    with _inference_lock:
        if _worker is None:
            _worker = ProcessPoolExecutor(
                max_workers=1,
                mp_context=multiprocessing.get_context("spawn"),
                initializer=_initialize_worker,
            )
        try:
            return _worker.submit(_recognize, bytes(audio), locale).result()
        except BrokenProcessPool as exc:
            _worker.shutdown(wait=False, cancel_futures=True)
            _worker = None
            logger.exception("Speech worker exited unexpectedly")
            raise SpeechUnavailable(
                "The speech worker stopped. Tap the microphone to retry."
            ) from exc


def close_worker():
    global _worker
    with _inference_lock:
        if _worker is not None:
            _worker.shutdown()
            _worker = None


if __name__ == "__main__":
    try:
        model()
    except SpeechUnavailable:
        from huggingface_hub import snapshot_download

        snapshot_download(
            "Systran/faster-whisper-base",
            local_dir=str(MODEL_DIR),
            allow_patterns=list(MODEL_FILES),
        )
        model()
    print("Local Whisper base model is ready.")
