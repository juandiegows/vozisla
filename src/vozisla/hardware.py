"""Detecta GPU/RAM/CPU y elige el modelo de Whisper que va fluido en este equipo."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Hardware:
    gpu_name: str = ""
    vram_gb: float = 0.0  # 0 = sin GPU NVIDIA utilizable
    ram_gb: float = 0.0
    threads: int = 1

    @property
    def cuda(self) -> bool:
        return self.vram_gb > 0


@dataclass(frozen=True)
class Plan:
    model: str
    device: str  # cuda | cpu
    compute_type: str
    beam_size: int
    preview_interval_ms: int
    preview_seconds: int
    reason: str


def _ram_gb() -> float:
    if sys.platform != "win32":
        try:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
        except (ValueError, OSError, AttributeError):
            return 0.0

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return 0.0
    return status.ullTotalPhys / 1024**3


def _nvidia_gpu() -> tuple[str, float]:
    """Nombre y VRAM (GB) de la primera GPU NVIDIA, vía nvidia-smi (viene con el controlador)."""
    try:
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5, creationflags=flags, check=True).stdout
        name, mem = out.strip().splitlines()[0].rsplit(",", 1)
        return name.strip(), float(mem) / 1024
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return "", 0.0


def _cuda_libs_available() -> bool:
    """CTranslate2 necesita las DLL de cuBLAS/cuDNN (extra «cuda»); sin ellas no vale la pena intentar la GPU."""
    try:
        import importlib.util

        return importlib.util.find_spec("nvidia.cublas") is not None and \
            importlib.util.find_spec("nvidia.cudnn") is not None
    except (ImportError, ValueError):
        return False


def detect() -> Hardware:
    if os.environ.get("VOZISLA_FORCE_CPU"):  # diagnóstico: simular un equipo sin GPU NVIDIA
        return Hardware(ram_gb=round(_ram_gb(), 1), threads=os.cpu_count() or 1)
    name, vram = _nvidia_gpu()
    if vram and not _cuda_libs_available():
        vram = 0.0
    return Hardware(gpu_name=name, vram_gb=round(vram, 1), ram_gb=round(_ram_gb(), 1), threads=os.cpu_count() or 1)


def plan(hw: Hardware, model: str = "auto") -> Plan:
    """Modelo y ajustes según el equipo. Con model != "auto" respeta la elección y solo ajusta el resto."""
    if hw.cuda:
        if hw.vram_gb >= 5:
            auto, compute, why = "large-v3-turbo", "float16", f"GPU {hw.gpu_name} ({hw.vram_gb:g} GB)"
        elif hw.vram_gb >= 3:
            auto, compute, why = "large-v3-turbo", "int8_float16", f"GPU con {hw.vram_gb:g} GB: turbo en int8"
        else:
            auto, compute, why = "small", "int8_float16", f"GPU con {hw.vram_gb:g} GB: modelo small"
        return Plan(model if model != "auto" else auto, "cuda", compute, beam_size=5,
                    preview_interval_ms=1300, preview_seconds=24, reason=why)

    if hw.ram_gb >= 8 and hw.threads >= 8:
        auto, why = "small", "CPU potente"
    elif hw.ram_gb >= 4 and hw.threads >= 4:
        auto, why = "base", "CPU de gama media"
    else:
        auto, why = "tiny", "equipo modesto"
    # En CPU: búsqueda voraz (beam 1) y vista previa más espaciada y corta para no saturar el procesador
    slow = hw.threads < 4 or hw.ram_gb < 4
    return Plan(model if model != "auto" else auto, "cpu", "int8", beam_size=1,
                preview_interval_ms=6000 if slow else 3500, preview_seconds=8 if slow else 12,
                reason=f"{why}: {hw.threads} hilos, {hw.ram_gb:g} GB RAM, sin GPU NVIDIA")
