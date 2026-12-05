"""Herramientas de texto: muletillas, limpieza, estadísticas y exportación (SRT/VTT/MD)."""

from __future__ import annotations

import re

# Sonidos de relleno sueltos: "eh", "ehm", "mmm", "ah", "um"... (no toca palabras como "Ahora" o "este libro")
_SOUNDS = re.compile(r"(?i)\b(?:e+h+m*|e+m+|m{2,}|a+h+|u+h*m+|u+h+)\b[,.…]*\s*")
# Muletillas de palabra solo cuando van seguidas de coma: "este, ...", "o sea, ...", "e, ..." (Whisper escribe
# así el "eh"; sin coma "e" es conjunción: "padres e hijos")
_WORD_FILLERS = re.compile(r"(?i)\b(?:este|o sea|e+)\s*,\s*")
_SENTENCE_START = re.compile(r"(^|[.!?…]\s+)([¿¡]?)([a-záéíóúüñ])")


def tidy(text: str) -> str:
    """Normaliza espacios y puntuación y pone mayúscula al inicio de cada oración."""
    out = re.sub(r"[ \t]+", " ", text)
    out = re.sub(r" +([,.;:!?])", r"\1", out)
    out = re.sub(r"([,;!?])(?=[A-Za-zÁÉÍÓÚÜÑáéíóúüñ¿¡])", r"\1 ", out)
    out = re.sub(r",+\s*([.!?])", r"\1", out)
    out = re.sub(r",{2,}", ",", out)
    out = out.strip(" ,\t")
    return _SENTENCE_START.sub(lambda m: m.group(1) + m.group(2) + m.group(3).upper(), out)


def clean_fillers(text: str) -> str:
    return tidy(_WORD_FILLERS.sub("", _SOUNDS.sub("", text)))


def join_segments(rows: list[dict]) -> str:
    return tidy(" ".join(r["text"].strip() for r in rows if r["text"].strip()))


_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


def sanitize_for_paste(text: str) -> str:
    """Una sola línea sin caracteres de control ni de dirección (bidi).

    El texto puede venir de audio ajeno (un video, otra persona): sin saltos de línea, pegarlo en una
    terminal nunca ejecuta un comando por sí solo.
    """
    return re.sub(r"\s+", " ", _CONTROL.sub("", text)).strip()


def stats(text: str) -> dict:
    words = len(re.findall(r"\w+", text))
    return {"words": words, "chars": len(text), "minutes_read": words / 200}


def _ts(seconds: float, sep: str = ",") -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def to_srt(segments: list[dict]) -> str:
    return "\n".join(f"{i}\n{_ts(s['start'])} --> {_ts(s['end'])}\n{s['text'].strip()}\n"
                     for i, s in enumerate(segments, 1))


def to_vtt(segments: list[dict]) -> str:
    body = "\n".join(f"{_ts(s['start'], '.')} --> {_ts(s['end'], '.')}\n{s['text'].strip()}\n" for s in segments)
    return "WEBVTT\n\n" + body


def to_markdown(title: str, text: str, segments: list[dict] | None = None, meta: str = "") -> str:
    parts = [f"# {title}", ""]
    if meta:
        parts += [f"_{meta}_", ""]
    parts += [text.strip(), ""]
    if segments:
        parts += ["## Marcas de tiempo", ""]
        parts += [f"- `{_ts(s['start'], '.')[:8]}` {s['text'].strip()}" for s in segments]
        parts.append("")
    return "\n".join(parts)


def format_duration(seconds: float) -> str:
    seconds = int(round(seconds or 0))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"
