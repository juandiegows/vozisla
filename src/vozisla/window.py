"""Ventana completa: historial, editor, herramientas de texto, exportación y ajustes."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetrics, QKeySequence, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QSplitter, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from vozisla import textools
from vozisla.config import LANGUAGES, MODEL_LABELS, MODELS, Config
from vozisla.history import History
from vozisla.winutil import parse_hotkey, set_clipboard_text, set_startup, startup_enabled

MEDIA_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".opus", ".flac", ".aac", ".wma", ".webm", ".mp4", ".mkv",
                    ".mov", ".avi"}
MEDIA_FILTER = ("Audio y video (*.wav *.mp3 *.m4a *.ogg *.opus *.flac *.aac *.wma *.webm *.mp4 *.mkv *.mov *.avi);;"
                "Todos (*.*)")

STYLE = """
QWidget { background: #141416; color: #ececf0; font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 10pt; }
QPlainTextEdit, QLineEdit, QComboBox {
    background: #1d1d21; border: 1px solid #2c2c32; border-radius: 8px; padding: 6px 8px; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border-color: #0a84ff; }
QPlainTextEdit { font-size: 12pt; padding: 14px; selection-background-color: #0a84ff; }
QListWidget { background: transparent; border: none; outline: none; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url(@CHEVRON@); width: 12px; height: 12px; }
QComboBox QAbstractItemView { background: #1d1d21; border: 1px solid #2c2c32; selection-background-color: #2c2c34;
    outline: none; padding: 4px; }
QPushButton, QToolButton { background: #26262c; border: 1px solid #33333a; border-radius: 8px; padding: 6px 12px; }
QPushButton:hover, QToolButton:hover { background: #303037; border-color: #44444c; }
QPushButton:pressed, QToolButton:pressed { background: #1f1f24; }
QPushButton#danger:hover { background: #4a2326; border-color: #ff453a; }
QPushButton::menu-indicator { image: none; width: 0; }
QMenu { background: #1d1d21; border: 1px solid #2c2c32; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 6px; }
QMenu::item:selected { background: #2c2c34; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 2px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px 4px; }
QScrollBar::handle:vertical { background: #3a3a42; border-radius: 3px; min-height: 32px; }
QScrollBar::handle:horizontal { background: #3a3a42; border-radius: 3px; min-width: 32px; }
QScrollBar::handle:hover { background: #55555f; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QStatusBar { background: #101012; color: #9a9aa2; border-top: 1px solid #232328; }
QStatusBar::item { border: none; }
QStatusBar QLabel { background: transparent; color: #9a9aa2; padding: 4px 10px; }
QWidget#panel { background: #19191c; border: 1px solid #26262b; border-radius: 10px; }
QLabel#empty { color: #6e6e76; background: transparent; }
QPushButton#rec { background: #ff453a; border: none; color: white; font-weight: 600; padding: 8px 18px; }
QPushButton#rec[recording="true"] { background: #3a3a40; }
QProgressBar { border: none; background: #26262c; border-radius: 4px; height: 8px; text-align: center; }
QProgressBar::chunk { background: #0a84ff; border-radius: 4px; }
QLabel#muted { color: #9a9aa2; }
QSplitter::handle { background: #141416; }
"""


def _two_lines(fm: QFontMetrics, text: str, width: int) -> list[str]:
    """Corta el texto en máximo dos líneas; la segunda termina en «…» si no cabe."""
    words, line, i = text.split(), "", 0
    while i < len(words):
        candidate = f"{line} {words[i]}".strip()
        if fm.horizontalAdvance(candidate) > width:
            break
        line, i = candidate, i + 1
    if i == 0:
        return [fm.elidedText(text, Qt.ElideRight, width)]
    rest = " ".join(words[i:])
    return [line] + ([fm.elidedText(rest, Qt.ElideRight, width)] if rest else [])


class HistoryDelegate(QStyledItemDelegate):
    """Tarjeta del historial: origen, fecha, duración y dos líneas de vista previa (sin scroll horizontal)."""

    HEIGHT = 70

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), self.HEIGHT)

    def paint(self, p: QPainter, option, index) -> None:
        data = index.data(Qt.UserRole + 1) or {}
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(option.rect).adjusted(4, 3, -4, -3)
        selected = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        if selected or hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2c2c34") if selected else QColor("#222228"))
            p.drawRoundedRect(r, 8, 8)
        if selected:
            p.setBrush(QColor("#0a84ff"))
            p.drawRoundedRect(QRectF(r.left() + 1, r.top() + 12, 3, r.height() - 24), 1.5, 1.5)

        base = QFont(option.font)
        small = QFont(base)
        small.setPointSizeF(base.pointSizeF() - 1)
        head = QRectF(r.left() + 14, r.top() + 8, r.width() - 26, 18)
        is_mic = data.get("source") == "mic"
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ff453a") if is_mic else QColor("#0a84ff"))
        p.drawEllipse(QRectF(head.left(), head.center().y() - 3.5, 7, 7))

        fm_small = QFontMetrics(small)
        duration = data.get("duration_text", "")
        dur_w = fm_small.horizontalAdvance(duration) + 4
        p.setFont(small)
        p.setPen(QColor("#8e8e96"))
        p.drawText(head, Qt.AlignRight | Qt.AlignVCenter, duration)
        label = data.get("when", "") + ("" if is_mic else f" · {data.get('title', '')}")
        p.setPen(QColor("#c8c8d0"))
        label_rect = head.adjusted(14, 0, -dur_w - 6, 0)
        p.drawText(label_rect, Qt.AlignLeft | Qt.AlignVCenter,
                   fm_small.elidedText(label, Qt.ElideRight, int(label_rect.width())))

        p.setFont(base)
        p.setPen(QColor("#f2f2f5") if selected else QColor("#d6d6dc"))
        fm = QFontMetrics(base)
        body_w = int(r.width() - 26)
        y = head.bottom() + 4
        for line in _two_lines(fm, data.get("preview", ""), body_w):
            p.drawText(QRectF(r.left() + 14, y, body_w, fm.height()), Qt.AlignLeft | Qt.AlignVCenter, line)
            y += fm.height()
        p.restore()


class SettingsDialog(QDialog):
    def __init__(self, cfg: Config, devices: list[tuple[int, str]], parent=None, engine_info: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Ajustes · VozIsla")
        self.setMinimumWidth(460)
        self._cfg = cfg
        form = QFormLayout(self)

        self.model = QComboBox()
        for name in MODELS:
            self.model.addItem(MODEL_LABELS.get(name, name), name)
        self.model.setCurrentIndex(max(0, self.model.findData(cfg.model)))
        form.addRow("Modelo Whisper", self.model)
        if engine_info:
            info = QLabel(engine_info, objectName="muted", wordWrap=True)
            form.addRow("", info)

        self.language = QComboBox()
        for code, name in LANGUAGES.items():
            self.language.addItem(name, code)
        self.language.setCurrentIndex(max(0, self.language.findData(cfg.language)))
        form.addRow("Idioma", self.language)

        self.device = QComboBox()
        self.device.addItem("Predeterminado del sistema", None)
        for idx, name in devices:
            self.device.addItem(name, idx)
        self.device.setCurrentIndex(max(0, self.device.findData(cfg.input_device)))
        form.addRow("Micrófono", self.device)

        self.hotkey = QLineEdit(cfg.hotkey)
        self.hotkey.setPlaceholderText("ctrl+alt+space")
        form.addRow("Atajo global", self.hotkey)

        self.translate = QCheckBox("Traducir al inglés (en vez de transcribir)")
        self.translate.setChecked(cfg.translate)
        self.auto_paste = QCheckBox("Pegar automáticamente en la app activa al dictar")
        self.auto_paste.setChecked(cfg.auto_paste)
        self.live = QCheckBox("Vista previa en vivo mientras hablas")
        self.live.setChecked(cfg.live_preview)
        self.fillers = QCheckBox("Quitar muletillas (eh, mmm, este, o sea…)")
        self.fillers.setChecked(cfg.remove_fillers)
        self.save_audio = QCheckBox("Guardar el audio de cada grabación")
        self.save_audio.setChecked(cfg.save_audio)
        self.island = QCheckBox("Mostrar la isla")
        self.island.setChecked(cfg.show_island)
        self.startup = QCheckBox("Iniciar con Windows")
        self.startup.setChecked(startup_enabled())
        for box in (self.translate, self.auto_paste, self.live, self.fillers, self.save_audio, self.island,
                    self.startup):
            form.addRow(box)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _accept(self) -> None:
        combo = self.hotkey.text().strip().lower()
        try:
            parse_hotkey(combo)
        except ValueError as exc:
            QMessageBox.warning(self, "Atajo no válido", str(exc))
            return
        c = self._cfg
        c.model, c.language, c.hotkey = self.model.currentData(), self.language.currentData(), combo
        c.input_device = self.device.currentData()
        c.translate, c.auto_paste, c.live_preview = (self.translate.isChecked(), self.auto_paste.isChecked(),
                                                     self.live.isChecked())
        c.remove_fillers, c.save_audio, c.show_island = (self.fillers.isChecked(), self.save_audio.isChecked(),
                                                          self.island.isChecked())
        try:
            set_startup(self.startup.isChecked())
        except OSError as exc:
            QMessageBox.warning(self, "Inicio con Windows", str(exc))
        self.accept()


class MainWindow(QMainWindow):
    record_clicked = Signal()
    files_requested = Signal(list)
    settings_requested = Signal()

    def __init__(self, cfg: Config, history: History) -> None:
        super().__init__()
        self.cfg = cfg
        self.history = history
        self.current: dict | None = None
        self.setWindowTitle("VozIsla — voz a texto")
        self.resize(1100, 680)
        self.setAcceptDrops(True)
        chevron = (Path(__file__).parent / "assets" / "chevron-down.svg").as_posix()
        self.setStyleSheet(STYLE.replace("@CHEVRON@", chevron))

        # Historial
        self.search = QLineEdit(placeholderText="Buscar en el historial…")
        self.search.textChanged.connect(lambda: self.refresh_history())
        self.search.setClearButtonEnabled(True)
        self.list = QListWidget()
        self.list.setItemDelegate(HistoryDelegate(self.list))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setUniformItemSizes(True)
        self.list.setMouseTracking(True)
        self.list.currentItemChanged.connect(self._on_select)
        self.empty = QLabel("Aún no hay transcripciones.\nGraba o arrastra un audio.", objectName="empty",
                            alignment=Qt.AlignCenter)
        panel = QWidget(objectName="panel")
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(4, 6, 2, 6)
        pv.addWidget(self.list)
        pv.addWidget(self.empty)
        left = QWidget()
        left.setMinimumWidth(240)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(12, 12, 6, 12)
        lv.addWidget(self.search)
        lv.addWidget(panel, 1)

        # Barra superior
        self.btn_rec = QPushButton("●  Grabar", objectName="rec")
        self.btn_rec.clicked.connect(lambda: self.record_clicked.emit())
        btn_file = QPushButton("Transcribir archivo…")
        btn_file.clicked.connect(self._pick_files)
        self.lang = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(cfg.language)))
        self.lang.currentIndexChanged.connect(self._on_lang)
        btn_settings = QPushButton("Ajustes")
        btn_settings.clicked.connect(lambda: self.settings_requested.emit())
        top = QHBoxLayout()
        top.addWidget(self.btn_rec)
        top.addWidget(btn_file)
        top.addStretch(1)
        top.addWidget(QLabel("Idioma"))
        top.addWidget(self.lang)
        top.addWidget(btn_settings)

        # Editor
        self.editor = QPlainTextEdit(placeholderText="Graba, arrastra un audio/video aquí o elige un elemento del "
                                                     "historial. El texto se puede editar y se guarda solo.")
        self.editor.textChanged.connect(self._on_text_changed)
        self._save_timer = QTimer(self, singleShot=True, interval=700, timeout=self._save_text)

        # Herramientas
        tools = QHBoxLayout()
        for label, slot in (("Copiar", self.copy_text), ("Quitar muletillas", self._clean_fillers),
                            ("Ordenar texto", self._tidy), ("Escuchar audio", self._open_audio),
                            ("Eliminar", self._delete)):
            b = QPushButton(label, objectName="danger" if label == "Eliminar" else "")
            b.clicked.connect(slot)
            tools.addWidget(b)
        export = QPushButton("Exportar  ▾")
        menu = QMenu(export)
        for label, fmt in (("Texto (.txt)", "txt"), ("Subtítulos (.srt)", "srt"), ("Subtítulos web (.vtt)", "vtt"),
                           ("Markdown (.md)", "md")):
            menu.addAction(label, lambda f=fmt: self._export(f))
        export.setMenu(menu)
        tools.addWidget(export)
        tools.addStretch(1)
        self.stats = QLabel("", objectName="muted")
        tools.addWidget(self.stats)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(6, 12, 12, 12)
        rv.addLayout(top)
        self.meta = QLabel("", objectName="muted")
        rv.addWidget(self.meta)
        rv.addWidget(self.editor, 1)
        rv.addLayout(tools)

        split = QSplitter(childrenCollapsible=False)
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([320, 780])
        self.setCentralWidget(split)

        self.progress = QProgressBar(maximumWidth=220, visible=False)
        self.status_label = QLabel("Iniciando motor…")
        self.statusBar().addWidget(self.status_label, 1)
        self.statusBar().addPermanentWidget(self.progress)

        act = QAction(self, shortcut=QKeySequence("Ctrl+R"), triggered=lambda: self.record_clicked.emit())
        self.addAction(act)
        self.refresh_history()

    # --- Historial ---
    def refresh_history(self, select: int | None = None) -> None:
        keep = select if select is not None else (self.current or {}).get("id")
        self.list.blockSignals(True)
        self.list.clear()
        for item in self.history.list(self.search.text()):
            when = datetime.fromisoformat(item["created"]).strftime("%d/%m %H:%M")
            row = QListWidgetItem()
            row.setData(Qt.UserRole, item["id"])
            row.setData(Qt.UserRole + 1, {"source": item["source"], "when": when, "title": item["title"],
                                          "duration_text": textools.format_duration(item["duration"]),
                                          "preview": " ".join(item["text"][:300].split())})
            row.setToolTip(item["text"][:400])
            self.list.addItem(row)
            if item["id"] == keep:
                self.list.setCurrentItem(row)
        self.list.blockSignals(False)
        empty = self.list.count() == 0
        self.empty.setText("Sin resultados para la búsqueda." if empty and self.search.text().strip()
                           else "Aún no hay transcripciones.\nGraba o arrastra un audio.")
        self.empty.setVisible(empty)
        self.list.setVisible(not empty)
        if select is not None:
            self.show_item(self.history.get(select))

    def _on_select(self, row: QListWidgetItem | None) -> None:
        self._flush()
        self.show_item(self.history.get(row.data(Qt.UserRole)) if row else None)

    def show_item(self, item: dict | None) -> None:
        self.current = item
        self.editor.blockSignals(True)
        self.editor.setPlainText(item["text"] if item else "")
        self.editor.blockSignals(False)
        if item:
            lang = LANGUAGES.get(item["language"], item["language"] or "—")
            src = "Micrófono" if item["source"] == "mic" else item["title"]
            when = datetime.fromisoformat(item["created"]).strftime("%d/%m/%Y %H:%M")
            self.meta.setText(f"{src}  ·  {lang}  ·  {textools.format_duration(item['duration'])}  ·  {when}")
        else:
            self.meta.setText("")
        self._update_stats()

    # --- Editor y herramientas ---
    def _on_text_changed(self) -> None:
        self._update_stats()
        if self.current:
            self._save_timer.start()

    def _flush(self) -> None:
        if self._save_timer.isActive():
            self._save_timer.stop()
            self._save_text()

    def _save_text(self) -> None:
        if self.current:
            self.current["text"] = self.editor.toPlainText()
            self.history.update_text(self.current["id"], self.current["text"])

    def _update_stats(self) -> None:
        s = textools.stats(self.editor.toPlainText())
        self.stats.setText(f"{s['words']} palabras · {s['chars']} caracteres · {s['minutes_read']:.1f} min lectura")

    def _replace_text(self, text: str) -> None:
        cursor = self.editor.textCursor()
        cursor.select(cursor.SelectionType.Document)
        cursor.insertText(text)  # deja Ctrl+Z disponible

    def copy_text(self) -> None:
        set_clipboard_text(self.editor.toPlainText())
        self.status_label.setText("Texto copiado al portapapeles")

    def _clean_fillers(self) -> None:
        self._replace_text(textools.clean_fillers(self.editor.toPlainText()))

    def _tidy(self) -> None:
        self._replace_text(textools.tidy(self.editor.toPlainText()))

    def _open_audio(self) -> None:
        path = (self.current or {}).get("audio_path")
        # Solo medios: nunca lanzar un ejecutable/script aunque alguien lo haya arrastrado a la ventana
        if path and Path(path).suffix.lower() in MEDIA_EXTENSIONS and Path(path).is_file():
            os.startfile(path)  # noqa: S606 - abre con el reproductor del usuario
        else:
            self.status_label.setText("Este elemento no tiene audio guardado")

    def _delete(self) -> None:
        if not self.current:
            return
        if QMessageBox.question(self, "Eliminar", "¿Eliminar esta transcripción del historial?") != QMessageBox.Yes:
            return
        self._save_timer.stop()
        self.history.delete(self.current["id"])
        self.current = None
        self.refresh_history()
        self.show_item(None)

    def _export(self, fmt: str) -> None:
        if not self.current:
            return
        self._flush()
        item = self.current
        base = Path(item["title"]).stem if item["title"] else f"dictado-{item['created'][:10]}"
        path, _ = QFileDialog.getSaveFileName(self, "Exportar", str(Path.home() / "Documents" / f"{base}.{fmt}"),
                                              f"*.{fmt}")
        if not path:
            return
        segs = item["segments"]
        if fmt in ("srt", "vtt") and not segs:
            segs = [{"start": 0, "end": item["duration"], "text": item["text"]}]
        content = {"txt": lambda: item["text"], "srt": lambda: textools.to_srt(segs),
                   "vtt": lambda: textools.to_vtt(segs),
                   "md": lambda: textools.to_markdown(base, item["text"], item["segments"], self.meta.text())}[fmt]()
        Path(path).write_text(content, encoding="utf-8")
        self.status_label.setText(f"Exportado: {path}")

    # --- Grabación / archivos ---
    def set_recording(self, on: bool) -> None:
        self.btn_rec.setText("■  Detener" if on else "●  Grabar")
        self.btn_rec.setProperty("recording", on)
        self.btn_rec.style().unpolish(self.btn_rec)
        self.btn_rec.style().polish(self.btn_rec)

    def set_progress(self, value: float) -> None:
        self.progress.setVisible(0 <= value < 1)
        self.progress.setValue(int(max(0.0, value) * 100))

    def _pick_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Transcribir archivos", str(Path.home()), MEDIA_FILTER)
        if files:
            self.files_requested.emit(files)

    def _on_lang(self) -> None:
        self.cfg.language = self.lang.currentData()
        self.cfg.save()

    def sync_from_config(self) -> None:
        self.lang.blockSignals(True)
        self.lang.setCurrentIndex(max(0, self.lang.findData(self.cfg.language)))
        self.lang.blockSignals(False)

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        files = [u.toLocalFile() for u in event.mimeData().urls()
                 if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in MEDIA_EXTENSIONS]
        if files:
            self.files_requested.emit(files)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._flush()
        event.ignore()
        self.hide()  # sigue en la bandeja y en la isla
