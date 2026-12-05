"""Arranque y orquestación: isla + ventana + bandeja + atajo global + motor Whisper."""

from __future__ import annotations

import getpass
import logging
import logging.handlers
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from vozisla.audio import SAMPLE_RATE, Recorder, input_devices, save_wav, warm_up
from vozisla.config import AUDIO_DIR, DATA_DIR, Config
from vozisla.engine import Engine
from vozisla.history import History
from vozisla.island import Island, draw_mic
from vozisla.textools import clean_fillers, sanitize_for_paste
from vozisla.window import MainWindow, SettingsDialog
from vozisla.winutil import GlobalHotkey, paste_into_active_window, pretty_hotkey, set_clipboard_text

log = logging.getLogger("vozisla")
INSTANCE_KEY = f"VozIsla-{getpass.getuser()}"  # por usuario: otra cuenta no puede suplantarlo


def make_icon(recording: bool = False) -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 69, 58) if recording else QColor(12, 12, 14))
    p.drawRoundedRect(QRectF(2, 2, 60, 60), 18, 18)
    draw_mic(p, QPointF(32, 33), 38, QColor(255, 255, 255))
    p.end()
    return QIcon(pix)


class Controller:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.cfg = Config.load()
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        self.history = History(DATA_DIR / "historial.db")
        self.recorder = Recorder()
        self.engine = Engine(self.cfg)
        self.island = Island(self.recorder)
        self.window = MainWindow(self.cfg, self.history)
        self.hotkey: GlobalHotkey | None = None
        self.session = 0
        self.origin = ""
        self.pending_files = 0

        self.partial_timer = QTimer(interval=1300, timeout=self._push_partial)
        self.preview_seconds = 24  # se ajusta al equipo cuando carga el modelo
        self.icon_idle, self.icon_rec = make_icon(False), make_icon(True)

        # Menú compartido por bandeja e isla
        self.menu = QMenu()
        self.act_rec = self.menu.addAction("Grabar", lambda: self.toggle("menu"))
        self.menu.addAction("Abrir VozIsla", self.show_window)
        self.menu.addAction("Transcribir archivo…", self.window._pick_files)
        self.act_island = self.menu.addAction("Mostrar isla", self._toggle_island)
        self.act_island.setCheckable(True)
        self.act_island.setChecked(self.cfg.show_island)
        self.menu.addAction("Centrar isla arriba", self._center_island)
        self.menu.addAction("Ajustes…", self.open_settings)
        self.menu.addSeparator()
        self.menu.addAction("Salir", self.quit)
        self.island.menu = self.menu

        self.tray = QSystemTrayIcon(self.icon_idle)
        self.tray.setToolTip("VozIsla")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_tray)
        self.tray.show()

        # Señales
        self.island.toggle_requested.connect(lambda: self.toggle("island"))
        self.island.open_requested.connect(self.show_window)
        self.island.copy_requested.connect(self._copy_last)
        self.island.quit_requested.connect(self.quit)
        self.island.moved.connect(self._on_island_moved)
        self.recorder.failed.connect(self._on_mic_failed)
        self.window.record_clicked.connect(lambda: self.toggle("window"))
        self.window.files_requested.connect(self.transcribe_files)
        self.window.settings_requested.connect(self.open_settings)
        self.engine.status.connect(self._on_status)
        self.engine.loaded.connect(self._on_loaded)
        self.engine.partial.connect(self._on_partial)
        self.engine.progress.connect(self._on_progress)
        self.engine.finished.connect(self._on_finished)
        self.engine.failed.connect(self._on_failed)

        self._start_hotkey()
        warm_up()
        self.engine.preload()
        self.island.place(self.cfg.island_pos)
        if self.cfg.show_island:
            self.island.show()
        else:
            self.show_window()
        self.last_text = ""

    # --- Grabación ---
    def toggle(self, origin: str) -> None:
        if self.recorder.recording:
            self.stop()
        else:
            self.start(origin)

    def start(self, origin: str) -> None:
        self.recorder.start(self.cfg.input_device)  # abre en segundo plano; si falla llega _on_mic_failed
        self.session += 1
        self.origin = origin
        self.island.start_recording()
        self.window.set_recording(True)
        self.tray.setIcon(self.icon_rec)
        self.act_rec.setText("Detener grabación")
        if self.cfg.live_preview:
            self.partial_timer.start()

    def stop(self) -> None:
        self.partial_timer.stop()
        was_open = self.recorder.mic_open
        audio = self.recorder.stop()
        self.window.set_recording(False)
        self.tray.setIcon(self.icon_idle)
        self.act_rec.setText("Grabar")
        seconds = audio.size / SAMPLE_RATE
        if seconds < 0.4:
            self.island.show_message("Grabación demasiado corta" if was_open
                                     else "El micrófono aún no respondía; intenta de nuevo")
            return
        audio_path = ""
        if self.cfg.save_audio:
            path = AUDIO_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.wav"
            save_wav(path, audio)
            audio_path = str(path)
        self.island.set_processing()
        self.engine.transcribe(audio, {"source": "mic", "origin": self.origin, "audio_path": audio_path,
                                       "title": ""})

    def _on_mic_failed(self, message: str) -> None:
        log.error("No se pudo abrir el micrófono: %s", message)
        self.partial_timer.stop()
        self.window.set_recording(False)
        self.tray.setIcon(self.icon_idle)
        self.act_rec.setText("Grabar")
        self.island.show_message(f"Micrófono no disponible: {message}", error=True)

    def _push_partial(self) -> None:
        if self.recorder.recording and not self.engine.busy:
            self.engine.request_partial(self.session, self.recorder.snapshot(last_seconds=self.preview_seconds))

    def transcribe_files(self, files: list[str]) -> None:
        for f in files:
            self.pending_files += 1
            self.engine.transcribe_file(f, {"source": "file", "origin": "file", "audio_path": f,
                                            "title": Path(f).name})
        if not self.recorder.recording:
            self.island.set_processing(0.0)
        self.window.status_label.setText(f"Transcribiendo {len(files)} archivo(s)…")

    # --- Resultados del motor ---
    def _on_partial(self, session: int, text: str) -> None:
        if session == self.session and self.recorder.recording:
            self.island.set_partial(text)

    def _on_progress(self, value: float) -> None:
        self.window.set_progress(value)
        if self.island.state == "processing":
            self.island.set_processing(value)

    def _on_finished(self, result: dict) -> None:
        if result["source"] == "file":
            self.pending_files = max(0, self.pending_files - 1)
        text = result["text"]
        if self.cfg.remove_fillers:
            text = clean_fillers(text)
        if not text.strip():
            self.island.show_message("No se detectó voz")
            return
        item_id = self.history.add({**result, "text": text})
        self.window.refresh_history(select=item_id)
        self.last_text = text
        took = result.get("elapsed", 0)
        self.window.status_label.setText(f"{self.engine.device} · {result['duration']:.1f}s de audio en {took:.1f}s")

        if result["source"] == "mic":
            set_clipboard_text(sanitize_for_paste(text))
            paste = (self.cfg.auto_paste and result.get("origin") in ("hotkey", "island")
                     and QApplication.activeWindow() is None)  # nunca pegar dentro de la propia app
            if paste:
                QTimer.singleShot(80, paste_into_active_window)
            if not self.recorder.recording:
                self.island.show_result(text, paste)
        else:
            if not self.recorder.recording:
                self.island.show_result(f"{result['title']}: {text}", False)
            self.tray.showMessage("VozIsla", f"Listo: {result['title']}", QSystemTrayIcon.Information, 4000)

    def _on_failed(self, message: str) -> None:
        self.window.set_progress(1.0)
        self.island.show_message(f"Error: {message}", error=True)
        self.window.status_label.setText(f"Error: {message}")

    def _on_status(self, message: str) -> None:
        self.island.set_ready(False)
        self.window.status_label.setText(message)

    def _on_loaded(self, device: str, gpu: bool) -> None:
        if self.engine.plan:
            self.partial_timer.setInterval(self.engine.plan.preview_interval_ms)
            self.preview_seconds = self.engine.plan.preview_seconds
        self.island.set_ready(True, gpu)
        self.window.status_label.setText(f"Listo · {device}")
        if not gpu and "CUDA no disponible" in device:
            # Había GPU NVIDIA pero falló: avisar. En equipos sin NVIDIA usar CPU es lo esperado.
            self.island.show_message("Whisper en CPU: la GPU no respondió (ver barra de estado)", error=True)

    # --- Ventana / ajustes ---
    def _copy_last(self) -> None:
        if self.last_text:
            set_clipboard_text(self.last_text)
            self.island.show_message("Copiado al portapapeles")

    def show_window(self) -> None:
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def _on_tray(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_window()

    def _on_island_moved(self, x: int, y: int) -> None:
        self.cfg.island_pos = [x, y]
        self.cfg.save()

    def _center_island(self) -> None:
        self.cfg.island_pos = None
        self.cfg.save()
        self.island.place()
        self.island.show()

    def _toggle_island(self) -> None:
        self.cfg.show_island = self.act_island.isChecked()
        self.cfg.save()
        self.island.setVisible(self.cfg.show_island)

    def open_settings(self) -> None:
        try:
            devices = input_devices()
        except Exception:  # noqa: BLE001
            devices = []
        old_hotkey, old_model = self.cfg.hotkey, self.cfg.model
        plan = self.engine.plan
        info = f"En uso: {self.engine.device} — {plan.reason}" if plan else "El modelo aún se está cargando…"
        dialog = SettingsDialog(self.cfg, devices, self.window if self.window.isVisible() else None, info)
        if dialog.exec() != SettingsDialog.Accepted:
            return
        self.cfg.save()
        self.window.sync_from_config()
        self.act_island.setChecked(self.cfg.show_island)
        self.island.setVisible(self.cfg.show_island)
        if self.cfg.hotkey != old_hotkey:
            self._start_hotkey()
        if self.cfg.model != old_model:
            self.engine.preload()

    def _start_hotkey(self) -> None:
        if self.hotkey:
            self.hotkey.stop()
        self.hotkey = GlobalHotkey(self.cfg.hotkey)
        self.hotkey.triggered.connect(lambda: self.toggle("hotkey"))
        self.hotkey.failed.connect(lambda msg: self.island.show_message(msg, error=True))
        self.hotkey.start()
        self.island.hint = pretty_hotkey(self.cfg.hotkey)

    def quit(self) -> None:
        if self.recorder.recording:
            self.recorder.stop()
        if self.hotkey:
            self.hotkey.stop()
        self.engine.shutdown()
        self.window._flush()
        self.tray.hide()
        self.app.quit()


def _already_running() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        return True
    return False


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.handlers.RotatingFileHandler(
                            DATA_DIR / "vozisla.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")])
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("VozIsla")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    if _already_running():
        return
    mutex = None
    if sys.platform == "win32":  # el instalador (AppMutex) lo usa para pedir cerrar VozIsla antes de actualizar
        import ctypes

        mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "VozIslaRunning")

    controller = Controller(app)
    app.setWindowIcon(controller.icon_idle)

    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)  # solo el usuario actual puede conectarse
    QLocalServer.removeServer(INSTANCE_KEY)
    server.listen(INSTANCE_KEY)

    def on_connection() -> None:
        sock = server.nextPendingConnection()
        if sock:
            sock.disconnectFromServer()
            sock.deleteLater()
        controller.show_window()

    server.newConnection.connect(on_connection)

    code = app.exec()
    if mutex:
        ctypes.windll.kernel32.CloseHandle(mutex)
    sys.exit(code)


if __name__ == "__main__":
    main()
