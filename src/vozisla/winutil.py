"""Utilidades Win32: atajo global, pegar en la app activa, ventana sin foco, inicio con Windows."""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
import time
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal

log = logging.getLogger(__name__)

IS_WINDOWS = sys.platform == "win32"

MODIFIERS = {"ctrl": 0x0002, "control": 0x0002, "alt": 0x0001, "shift": 0x0004, "win": 0x0008}
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
_NAMED_KEYS = {"space": 0x20, "espacio": 0x20, "enter": 0x0D, "tab": 0x09, "pause": 0x13, "insert": 0x2D,
               "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "scrolllock": 0x91}


def parse_hotkey(combo: str) -> tuple[int, int]:
    """'ctrl+alt+space' -> (modificadores, código virtual). Lanza ValueError si no es válido."""
    mods, vk = 0, None
    for part in (p.strip().lower() for p in combo.split("+")):
        if not part:
            continue
        if part in MODIFIERS:
            mods |= MODIFIERS[part]
        elif vk is not None:
            raise ValueError(f"Atajo con más de una tecla principal: {combo!r}")
        elif part in _NAMED_KEYS:
            vk = _NAMED_KEYS[part]
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 24:
            vk = 0x70 + int(part[1:]) - 1
        else:
            raise ValueError(f"Tecla desconocida: {part!r}")
    if vk is None:
        raise ValueError(f"Atajo sin tecla principal: {combo!r}")
    if not mods and not (0x70 <= vk <= 0x87):
        raise ValueError("Usa al menos un modificador (ctrl, alt, shift, win) salvo con teclas F")
    return mods, vk


def pretty_hotkey(combo: str) -> str:
    names = {"ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "shift": "Mayús", "win": "Win", "space": "Espacio"}
    return "+".join(names.get(p.strip().lower(), p.strip().upper()) for p in combo.split("+") if p.strip())


class GlobalHotkey(QObject):
    """RegisterHotKey en un hilo con su propio bucle de mensajes."""

    triggered = Signal()
    failed = Signal(str)

    def __init__(self, combo: str) -> None:
        super().__init__()
        self.combo = combo
        self._thread: threading.Thread | None = None
        self._tid = 0

    def start(self) -> None:
        if not IS_WINDOWS:
            self.failed.emit("Atajo global solo disponible en Windows")
            return
        try:
            mods, vk = parse_hotkey(self.combo)
        except ValueError as exc:
            self.failed.emit(str(exc))
            return
        self._thread = threading.Thread(target=self._run, args=(mods, vk), daemon=True, name="hotkey")
        self._thread.start()

    def _run(self, mods: int, vk: int) -> None:
        user32 = ctypes.windll.user32
        self._tid = ctypes.windll.kernel32.GetCurrentThreadId()
        if not user32.RegisterHotKey(None, 1, mods | MOD_NOREPEAT, vk):
            self._tid = 0
            self.failed.emit(f"No se pudo registrar {pretty_hotkey(self.combo)} (¿lo usa otra app?)")
            return
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    self.triggered.emit()
        finally:
            user32.UnregisterHotKey(None, 1)

    def stop(self) -> None:
        if self._tid:
            ctypes.windll.user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
        if self._thread:
            self._thread.join(timeout=1)
        self._thread, self._tid = None, 0


def paste_into_active_window() -> None:
    """Ctrl+V en la ventana activa, esperando a que el usuario suelte los modificadores del atajo."""
    if not IS_WINDOWS:
        return
    user32 = ctypes.windll.user32
    deadline = time.monotonic() + 1.5
    while time.monotonic() < deadline and any(user32.GetAsyncKeyState(vk) & 0x8000
                                              for vk in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
        time.sleep(0.02)
    keyup = 0x0002
    user32.keybd_event(0x11, 0, 0, 0)
    user32.keybd_event(0x56, 0, 0, 0)
    user32.keybd_event(0x56, 0, keyup, 0)
    user32.keybd_event(0x11, 0, keyup, 0)


def set_clipboard_text(text: str) -> None:
    """Copia al portapapeles sin subirlo al portapapeles en la nube de Windows (los dictados pueden ser privados)."""
    from PySide6.QtCore import QMimeData
    from PySide6.QtGui import QGuiApplication

    data = QMimeData()
    data.setText(text)
    if IS_WINDOWS:
        data.setData('application/x-qt-windows-mime;value="CanUploadToCloudClipboard"', b"\x00\x00\x00\x00")
    QGuiApplication.clipboard().setMimeData(data)


def make_no_activate(hwnd: int) -> None:
    """La isla no roba el foco: el texto se pega en la app donde estabas escribiendo."""
    if not IS_WINDOWS:
        return
    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    gwl_exstyle = -20
    style = user32.GetWindowLongPtrW(hwnd, gwl_exstyle)
    user32.SetWindowLongPtrW(hwnd, gwl_exstyle, style | 0x08000000 | 0x00000080 | 0x00000008)


_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _startup_command() -> str:
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    # -P: no añade la carpeta actual a sys.path (evita cargar un vozisla.py ajeno)
    return f'"{exe}" -P -m vozisla'


def startup_enabled() -> bool:
    if not IS_WINDOWS:
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, "VozIsla")
            return True
    except OSError:
        return False


def set_startup(enabled: bool) -> None:
    if not IS_WINDOWS:
        return
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, "VozIsla", 0, winreg.REG_SZ, _startup_command())
        else:
            try:
                winreg.DeleteValue(key, "VozIsla")
            except OSError:
                pass
