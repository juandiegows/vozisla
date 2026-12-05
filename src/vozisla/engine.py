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
from vozisla.hardware import Hardware, Plan, detect, plan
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
        self._model_key: tuple = ()
        self.hardware: Hardware | None = None
        self.plan: Plan | None = None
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
        if self.hardware is None:
            self.hardware = detect()
            log.info("Hardware: %s", self.hardware)
        p = plan(self.hardware, self._cfg.model)
        key = (p.model, p.device, p.compute_type)
        if self._model is not None and self._model_key == key:
            return self._model
        self._model = None
        if p.device == "cuda":
            _prepare_cuda()
        from faster_whisper import WhisperModel

        self.status.emit(f"Cargando {p.model}… (la primera vez se descarga)")
        note = ""
        try:
            model = self._load(WhisperModel, p)
        except Exception as exc:  # noqa: BLE001
            if p.device != "cuda":
                raise
            log.warning("CUDA no disponible, uso CPU: %s", exc)
            self.hardware = Hardware(ram_gb=self.hardware.ram_gb, threads=self.hardware.threads)
            p = plan(self.hardware, self._cfg.model)
            model = self._load(WhisperModel, p)
            note = f" (CUDA no disponible: {exc})"
            key = (p.model, p.device, p.compute_type)
        gpu = p.device == "cuda"
        self.plan, self._model, self._model_key = p, model, key
        self.device = f"{p.model} · {'GPU CUDA' if gpu else 'CPU'} {p.compute_type}{note}"
        log.info("Modelo listo: %s — %s", self.device, p.reason)
        self.loaded.emit(self.device, gpu)
        return model

    def _load(self, whisper_model, p: Plan):
        threads = self.hardware.threads if self.hardware else 1
        # En CPU: un hilo por núcleo físico aprox., dejando aire a la interfaz y al audio
        cpu_threads = max(1, min(8, threads // 2 if threads >= 4 else threads))
        model = whisper_model(p.model, device=p.device, compute_type=p.compute_type, cpu_threads=cpu_threads)
        if p.device == "cuda":
            # Calentamiento: si falta cuDNN/cuBLAS el error salta aquí y no en el primer dictado
            list(model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), language="es", beam_size=1)[0])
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
        segments, info = model.transcribe(source, beam_size=self.plan.beam_size if self.plan else 5, vad_filter=True,
                                          vad_parameters={"min_silence_duration_ms": 500}, **self._options())
        rows = []
        for seg in segments:
            rows.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": seg.text.strip()})
            if info.duration:
                self.progress.emit(min(1.0, seg.end / info.duration))
        self.progress.emit(1.0)
        self.finished.emit({**meta, "text": join_segments(rows), "segments": rows, "language": info.language,
                            "duration": info.duration, "elapsed": time.perf_counter() - start})
