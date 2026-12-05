"""Motor Whisper (faster-whisper) en un hilo propio. GPU primero; si CUDA falla cae a CPU y lo avisa."""

from __future__ import annotations

import logging
import os
import queue
import site
import threading
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from vozisla.audio import SAMPLE_RATE
from vozisla.config import Config
from vozisla.textools import join_segments

log = logging.getLogger(__name__)


def _prepare_cuda() -> None:
    """Hace visibles los DLL de nvidia-cublas-cu12 / nvidia-cudnn-cu12 instalados en el venv."""
    for base in site.getsitepackages():
        for sub in (r"nvidia\cublas\bin", r"nvidia\cudnn\bin"):
            folder = Path(base) / sub
            if folder.is_dir():
                os.environ["PATH"] = f"{folder};{os.environ['PATH']}"
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(str(folder))


class Engine(QObject):
    status = Signal(str)
    loaded = Signal(str, bool)  # descripción del dispositivo, ¿es GPU?
    partial = Signal(int, str)  # sesión, texto provisional
    progress = Signal(float)
    finished = Signal(object)  # dict con texto, segmentos y metadatos
    failed = Signal(str)

    def __init__(self, config: Config) -> None:
        super().__init__()
        self._cfg = config
        self._jobs: queue.Queue = queue.Queue()
        self._model = None
        self._model_name = ""
        self.device = ""
        self.busy = False
        self._thread = threading.Thread(target=self._run, daemon=True, name="whisper")
        self._thread.start()

    # --- API (hilo de la interfaz) ---
    def preload(self) -> None:
        self._jobs.put(("load",))

    def request_partial(self, session: int, audio: np.ndarray) -> None:
        self._jobs.put(("partial", session, audio))

    def transcribe(self, audio: np.ndarray, meta: dict) -> None:
        self._jobs.put(("full", audio, meta))

    def transcribe_file(self, path: str, meta: dict) -> None:
        self._jobs.put(("full", path, meta))

    def shutdown(self) -> None:
        self._jobs.put(None)

    # --- Hilo del motor ---
    def _run(self) -> None:
        while True:
            job = self._jobs.get()
            if job is None:
                return
            kind = job[0]
            if kind == "partial" and not self._jobs.empty():
                continue  # hay algo más nuevo: la vista previa vieja ya no sirve
            try:
                model = self._ensure_model()
                if kind == "partial":
                    self._partial(model, job[1], job[2])
                elif kind == "full":
                    self.busy = True
                    self._full(model, job[1], job[2])
            except Exception as exc:  # noqa: BLE001 - se informa a la interfaz
                log.exception("Fallo en el motor (%s)", kind)
                if kind != "partial":
                    self.failed.emit(f"{type(exc).__name__}: {exc}")
            finally:
                self.busy = False

    def _ensure_model(self):
        name = self._cfg.model
        if self._model is not None and self._model_name == name:
            return self._model
        self._model = None
        _prepare_cuda()
        from faster_whisper import WhisperModel

        self.status.emit(f"Cargando {name}… (la primera vez se descarga)")
        try:
            model = WhisperModel(name, device="cuda", compute_type="float16")
            # Calentamiento: si falta cuDNN/cuBLAS el error salta aquí y no en el primer dictado
            list(model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), language="es", beam_size=1)[0])
            self.device, gpu = f"{name} · GPU CUDA float16", True
        except Exception as exc:  # noqa: BLE001
            log.warning("CUDA no disponible, uso CPU: %s", exc)
            model = WhisperModel(name, device="cpu", compute_type="int8")
            self.device, gpu = f"{name} · CPU int8 (CUDA no disponible: {exc})", False
        self._model, self._model_name = model, name
        self.loaded.emit(self.device, gpu)
        return model

    def _options(self) -> dict:
        return {"language": self._cfg.language or None,
                "task": "translate" if self._cfg.translate else "transcribe"}

    def _partial(self, model, session: int, audio: np.ndarray) -> None:
        if audio.size < SAMPLE_RATE // 2:
            return
        segments, _ = model.transcribe(audio, beam_size=1, condition_on_previous_text=False,
                                       without_timestamps=True, vad_filter=True, **self._options())
        text = " ".join(s.text.strip() for s in segments).strip()
        if text:
            self.partial.emit(session, text)

    def _full(self, model, source, meta: dict) -> None:
        start = time.perf_counter()
        self.progress.emit(0.0)
        segments, info = model.transcribe(source, beam_size=5, vad_filter=True,
                                          vad_parameters={"min_silence_duration_ms": 500}, **self._options())
        rows = []
        for seg in segments:
            rows.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": seg.text.strip()})
            if info.duration:
                self.progress.emit(min(1.0, seg.end / info.duration))
        self.progress.emit(1.0)
        self.finished.emit({**meta, "text": join_segments(rows), "segments": rows, "language": info.language,
                            "duration": info.duration, "elapsed": time.perf_counter() - start})
