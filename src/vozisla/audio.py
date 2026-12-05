"""Grabación del micrófono a 16 kHz mono float32 (formato nativo de Whisper)."""

from __future__ import annotations

import threading
import time
import wave
from collections import deque
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

SAMPLE_RATE = 16000


def _close(stream) -> None:
    try:
        stream.stop()
        stream.close()
    except Exception:  # noqa: BLE001 - el dispositivo pudo desaparecer
        pass


def warm_up() -> None:
    """Inicializa PortAudio en segundo plano: algunos micrófonos USB tardan varios segundos en despertar."""
    def run() -> None:
        try:
            import sounddevice as sd

            sd.query_devices(kind="input")
        except Exception:  # noqa: BLE001
            pass
    threading.Thread(target=run, daemon=True, name="audio-warmup").start()


class Recorder(QObject):
    """Abre y cierra el micrófono fuera del hilo de la interfaz: PortAudio puede bloquearse segundos."""

    failed = Signal(str)
    opened = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._chunks: list[np.ndarray] = []
        self._levels: deque[float] = deque(maxlen=48)
        self._lock = threading.Lock()
        self._stream = None
        self._active = False
        self._token = 0
        self._started = 0.0
        self.level = 0.0

    @property
    def recording(self) -> bool:
        return self._active

    @property
    def mic_open(self) -> bool:
        return self._stream is not None

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self._started if self._active else 0.0

    def start(self, device: int | None = None) -> None:
        if self._active:
            return
        with self._lock:
            self._chunks = []
            self._levels.clear()
        self._token += 1
        self._active = True
        self._started = time.monotonic()
        threading.Thread(target=self._open, args=(device, self._token), daemon=True, name="mic-open").start()

    def _open(self, device: int | None, token: int) -> None:
        try:
            import sounddevice as sd

            stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=device,
                                    blocksize=SAMPLE_RATE // 20, callback=self._callback)
            stream.start()
        except Exception as exc:  # noqa: BLE001
            if token == self._token:
                self._active = False
                message = str(exc)
                if "device -1" in message:
                    message = "no hay micrófono predeterminado conectado (revisa Sonido > Entrada en Windows)"
                self.failed.emit(message)
            return
        with self._lock:
            current = token == self._token and self._active
            if current:
                self._stream = stream
        if current:
            self.opened.emit()
        else:
            _close(stream)  # se detuvo antes de que el micrófono respondiera

    def _callback(self, data, frames, time_info, status) -> None:  # hilo de audio
        mono = data[:, 0].copy()
        rms = float(np.sqrt(np.mean(mono * mono))) if mono.size else 0.0
        self.level = min(1.0, (rms * 18) ** 0.8)
        with self._lock:
            self._chunks.append(mono)
            self._levels.append(self.level)

    def stop(self) -> np.ndarray:
        self._active = False
        self._token += 1
        with self._lock:
            stream, self._stream = self._stream, None
        audio = self.snapshot()
        if stream is not None:
            threading.Thread(target=_close, args=(stream,), daemon=True, name="mic-close").start()
        self.level = 0.0
        return audio

    def snapshot(self, last_seconds: float | None = None) -> np.ndarray:
        with self._lock:
            chunks = list(self._chunks)
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        audio = np.concatenate(chunks)
        if last_seconds:
            audio = audio[-int(last_seconds * SAMPLE_RATE):]
        return audio

    def recent_levels(self) -> list[float]:
        with self._lock:
            return list(self._levels)


def save_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(pcm.tobytes())


def input_devices() -> list[tuple[int, str]]:
    """Micrófonos de la API de audio por defecto (evita ver cada uno repetido por MME/WASAPI/WDM)."""
    import sounddevice as sd

    try:
        default_api = sd.query_devices(kind="input")["hostapi"]
    except Exception:
        default_api = None
    return [(i, d["name"]) for i, d in enumerate(sd.query_devices())
            if d["max_input_channels"] > 0 and (default_api is None or d["hostapi"] == default_api)]
