"""Configuración persistente (JSON en %LOCALAPPDATA%\\VozIsla)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "VozIsla"
AUDIO_DIR = DATA_DIR / "grabaciones"
CONFIG_PATH = DATA_DIR / "config.json"

MODELS = ["large-v3-turbo", "large-v3", "distil-large-v3", "medium", "small", "base", "tiny"]
LANGUAGES = {
    "": "Automático",
    "es": "Español",
    "en": "Inglés",
    "pt": "Portugués",
    "fr": "Francés",
    "de": "Alemán",
    "it": "Italiano",
}


@dataclass
class Config:
    model: str = "large-v3-turbo"
    language: str = "es"
    translate: bool = False  # Whisper task="translate": cualquier idioma -> inglés
    hotkey: str = "ctrl+alt+space"
    auto_paste: bool = True  # pegar en la app activa al dictar con atajo o desde la isla
    live_preview: bool = True
    save_audio: bool = True
    remove_fillers: bool = False
    input_device: int | None = None
    show_island: bool = True
    island_pos: list[int] | None = None  # posición elegida arrastrando la isla; None = arriba al centro

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> Config:
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(raw, dict):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known})

    def save(self, path: Path = CONFIG_PATH) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
