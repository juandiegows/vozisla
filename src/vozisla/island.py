"""Modo isla: cápsula flotante arriba al centro que crece según el estado (tipo Dynamic Island)."""

from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath, QPen,
                           QRegion, QTextOption)
from PySide6.QtWidgets import QMenu, QWidget

from vozisla.audio import Recorder
from vozisla.winutil import make_no_activate

CANVAS_W, CANVAS_H = 560, 180
TOP = 6
SIZES = {
    "idle": (138, 34),
    "hover": (290, 38),
    "recording": (440, 78),
    "processing": (290, 42),
    "result": (500, 124),
    "message": (380, 42),
}
BG = QColor(10, 10, 12, 248)
FG = QColor(245, 245, 247)
MUTED = QColor(160, 160, 168)
RED = QColor(255, 69, 58)
GREEN = QColor(48, 209, 88)
AMBER = QColor(255, 179, 64)
BLUE = QColor(10, 132, 255)


def draw_mic(p: QPainter, center: QPointF, size: float, color: QColor) -> None:
    """Micrófono vectorial (cápsula + soporte)."""
    p.save()
    pen = QPen(color, max(1.4, size * 0.11), Qt.SolidLine, Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(color)
    w, h = size * 0.38, size * 0.58
    p.drawRoundedRect(QRectF(center.x() - w / 2, center.y() - size * 0.5, w, h), w / 2, w / 2)
    p.setBrush(Qt.NoBrush)
    arc = QRectF(center.x() - size * 0.36, center.y() - size * 0.3, size * 0.72, size * 0.62)
    p.drawArc(arc, 200 * 16, 140 * 16)
    p.drawLine(QPointF(center.x(), center.y() + size * 0.32), QPointF(center.x(), center.y() + size * 0.48))
    p.restore()


class Island(QWidget):
    toggle_requested = Signal()
    open_requested = Signal()
    copy_requested = Signal()
    quit_requested = Signal()
    moved = Signal(int, int)  # nueva posición tras arrastrarla

    def __init__(self, recorder: Recorder) -> None:
        flags = (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
                 | Qt.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setFixedSize(CANVAS_W, CANVAS_H)
        self.setWindowTitle("VozIsla")

        self._recorder = recorder
        self.menu: QMenu | None = None
        self.state = "idle"
        self.hint = "Ctrl+Alt+Espacio"
        self.ready = False  # modelo cargado
        self.gpu = True
        self._hover = False
        self._partial = ""
        self._result = ""
        self._pasted = False
        self._message = ""
        self._message_error = False
        self._progress = -1.0
        self._phase = 0.0
        self._buttons: dict[str, QRectF] = {}
        self._press_global: QPointF | None = None  # clic sostenido: arrastrar en vez de pulsar
        self._press_origin = QPoint()
        self._dragging = False

        self._pill = self._target_rect()
        self._from = self._pill
        self._anim = QVariantAnimation(self, duration=460, easingCurve=QEasingCurve.OutBack)
        self._anim.valueChanged.connect(self._set_pill)
        self._tick = QTimer(self, interval=33, timeout=self._on_tick)
        self._collapse = QTimer(self, singleShot=True, timeout=lambda: self.set_state("idle"))

        self._font = QFont("Segoe UI Variable Text", 10)
        self._font.setStyleStrategy(QFont.PreferAntialias)
        self._font_bold = QFont(self._font)
        self._font_bold.setWeight(QFont.DemiBold)
        self._font_small = QFont(self._font)
        self._font_small.setPointSizeF(9)
        self._set_pill(self._pill)

    # --- Posición y ventana ---
    def place(self, pos: tuple[int, int] | None = None) -> None:
        """Ubica la isla en la posición guardada (si sigue dentro de alguna pantalla) o arriba al centro."""
        if pos is not None:
            point = QPoint(pos[0] + CANVAS_W // 2, pos[1] + TOP + 10)
            if any(s.availableGeometry().contains(point) for s in QGuiApplication.screens()):
                self.move(pos[0], pos[1])
                return
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - CANVAS_W // 2, screen.top())

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        make_no_activate(int(self.winId()))

    # --- Estados ---
    def _key(self) -> str:
        if self.state == "idle" and self._hover:
            return "hover"
        return self.state

    def _target_rect(self) -> QRectF:
        w, h = SIZES[self._key()]
        if self.state == "result":
            h = self._result_height()
        return QRectF((CANVAS_W - w) / 2, TOP, w, h)

    def _result_height(self) -> float:
        fm = QFontMetrics(self._font)
        width = SIZES["result"][0] - 36
        text_h = fm.boundingRect(0, 0, int(width), 10_000, Qt.TextWordWrap, self._result).height()
        return min(CANVAS_H - TOP - 4, max(SIZES["result"][1], 30 + text_h + 40))

    def set_state(self, state: str) -> None:
        self.state = state
        self._collapse.stop()
        if state == "result" and not self._hover:
            self._collapse.start(8000)
        elif state == "message":
            self._collapse.start(4500)
        self._animate()

    def _animate(self) -> None:
        target = self._target_rect()
        if target == self._pill and self._anim.state() != QVariantAnimation.Running:
            self.update()
            return
        self._anim.stop()
        self._from = QRectF(self._pill)
        self._anim.setStartValue(QRectF(self._pill))
        self._anim.setEndValue(target)
        self._anim.start()
        self._tick.start()

    def _set_pill(self, rect: QRectF) -> None:
        self._pill = QRectF(rect)
        self.setMask(QRegion(self._pill.toAlignedRect().adjusted(-2, -2, 2, 2)))
        self.update()

    def start_recording(self) -> None:
        self._partial = ""
        self.set_state("recording")

    def set_partial(self, text: str) -> None:
        self._partial = text
        self.update()

    def set_processing(self, progress: float = -1.0) -> None:
        self._progress = progress
        if self.state != "processing":
            self.set_state("processing")
        else:
            self.update()

    def show_result(self, text: str, pasted: bool) -> None:
        self._result, self._pasted = text, pasted
        self.set_state("result")

    def show_message(self, text: str, error: bool = False) -> None:
        self._message, self._message_error = text, error
        self.set_state("message")

    def set_ready(self, ready: bool, gpu: bool = True) -> None:
        self.ready, self.gpu = ready, gpu
        self.update()

    def _on_tick(self) -> None:
        self._phase = (self._phase + 0.033) % 1000
        if self.state not in ("recording", "processing") and self._anim.state() != QVariantAnimation.Running:
            self._tick.stop()
        self.update()

    # --- Ratón ---
    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        if self.state == "result":
            self._collapse.stop()
        if self.state == "idle":
            self._animate()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        if self.state == "result":
            self._collapse.start(3500)
        if self.state == "idle":
            self._animate()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._press_global is not None and event.buttons() & Qt.LeftButton:
            delta = event.globalPosition() - self._press_global
            if not self._dragging and delta.manhattanLength() > 6:
                self._dragging = True
                self.setCursor(Qt.ClosedHandCursor)
            if self._dragging:
                self.move(self._press_origin + delta.toPoint())
                return
        if self._buttons:
            self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self._pill.contains(event.position()):
            return
        if event.button() == Qt.RightButton:
            if self.menu:
                self.menu.popup(event.globalPosition().toPoint())
            return
        if event.button() == Qt.LeftButton:
            self._press_global = event.globalPosition()
            self._press_origin = self.pos()
            self._dragging = False

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.LeftButton or self._press_global is None:
            return
        self._press_global = None
        if self._dragging:
            self._dragging = False
            self.unsetCursor()
            self.moved.emit(self.x(), self.y())
            return
        pos = event.position()
        if self._pill.contains(pos):
            self._click(pos)

    def _click(self, pos: QPointF) -> None:
        for name, rect in self._buttons.items():
            if rect.contains(pos):
                {"copy": self.copy_requested.emit, "open": self.open_requested.emit,
                 "close": lambda: self.set_state("idle"), "quit": self.quit_requested.emit}[name]()
                return
        if self.state == "result":
            self.open_requested.emit()
        elif self.state == "message":
            self.set_state("idle")
        elif self.state in ("idle", "recording"):
            self.toggle_requested.emit()

    # --- Pintado ---
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        r = self._pill
        radius = min(r.height() / 2, 24)
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        p.fillPath(path, BG)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawPath(path)
        p.setClipPath(path)

        # El contenido aparece cuando la cápsula ya casi tiene su tamaño final
        target = self._target_rect()
        closeness = 1.0 - min(1.0, abs(r.width() - target.width()) / 120 + abs(r.height() - target.height()) / 40)
        p.setOpacity(max(0.0, closeness))
        self._buttons = {}
        getattr(self, f"_paint_{self.state}")(p, r)
        p.end()

    def _paint_idle(self, p: QPainter, r: QRectF) -> None:
        cy = r.center().y()
        draw_mic(p, QPointF(r.left() + 22, cy), 15, FG)
        p.setFont(self._font_bold)
        p.setPen(FG)
        p.drawText(QRectF(r.left() + 36, r.top(), 80, r.height()), Qt.AlignVCenter | Qt.AlignLeft, "Dictar")
        color = (GREEN if self.gpu else AMBER) if self.ready else MUTED
        dot_x = r.right() - (44 if self._hover else 16)
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(dot_x, cy), 3.5, 3.5)
        if self._hover:
            p.setFont(self._font_small)
            p.setPen(MUTED)
            p.drawText(QRectF(r.left() + 96, r.top(), dot_x - 12 - (r.left() + 96), r.height()),
                       Qt.AlignVCenter | Qt.AlignRight, self.hint if self.ready else "Cargando modelo…")
            self._paint_close(p, QPointF(r.right() - 19, cy))

    def _paint_close(self, p: QPainter, center: QPointF) -> None:
        """Botón ✕ para cerrar VozIsla."""
        rect = QRectF(center.x() - 11, center.y() - 11, 22, 22)
        self._buttons["quit"] = rect
        hot = rect.contains(self.mapFromGlobal(QCursor.pos()).toPointF())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 69, 58, 220) if hot else QColor(255, 255, 255, 34))
        p.drawEllipse(rect)
        p.setPen(QPen(FG, 1.6, Qt.SolidLine, Qt.RoundCap))
        d = 4.0
        p.drawLine(QPointF(center.x() - d, center.y() - d), QPointF(center.x() + d, center.y() + d))
        p.drawLine(QPointF(center.x() + d, center.y() - d), QPointF(center.x() - d, center.y() + d))

    def _paint_recording(self, p: QPainter, r: QRectF) -> None:
        row = QRectF(r.left(), r.top(), r.width(), 38)
        cy = row.center().y()
        pulse = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(self._phase * 7))
        p.setPen(Qt.NoPen)
        glow = QColor(RED)
        glow.setAlphaF(0.25 * pulse)
        p.setBrush(glow)
        p.drawEllipse(QPointF(r.left() + 22, cy), 9, 9)
        p.setBrush(RED)
        p.drawEllipse(QPointF(r.left() + 22, cy), 5, 5)

        secs = int(self._recorder.elapsed)
        p.setFont(self._font_bold)
        p.setPen(FG)
        p.drawText(QRectF(r.left() + 38, row.top(), 70, row.height()), Qt.AlignVCenter | Qt.AlignLeft,
                   f"{secs // 60}:{secs % 60:02}")

        levels = self._recorder.recent_levels()[-34:]
        bar_w, gap = 3.0, 3.0
        right = r.right() - 20
        for i, lvl in enumerate(reversed(levels)):
            x = right - i * (bar_w + gap)
            if x < r.left() + 110:
                break
            h = 3 + lvl * 22
            color = QColor(FG)
            color.setAlphaF(0.35 + 0.65 * (1 - i / 34))
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x - bar_w, cy - h / 2, bar_w, h), 1.5, 1.5)

        p.setFont(self._font)
        p.setPen(MUTED if not self._partial else FG)
        text_rect = QRectF(r.left() + 18, r.top() + 38, r.width() - 36, r.height() - 44)
        if not self._recorder.mic_open:
            text = "Abriendo micrófono…"
        else:
            text = self._partial or "Escuchando… (clic o atajo para terminar)"
        p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetrics(self._font).elidedText(text, Qt.ElideLeft, int(text_rect.width())))

    def _paint_processing(self, p: QPainter, r: QRectF) -> None:
        cy = r.center().y()
        center = QPointF(r.left() + 22, cy)
        p.setPen(QPen(QColor(255, 255, 255, 40), 2.4))
        p.drawEllipse(center, 8, 8)
        p.setPen(QPen(BLUE, 2.4, Qt.SolidLine, Qt.RoundCap))
        start = int(-(self._phase * 360 * 1.6) % 360)
        p.drawArc(QRectF(center.x() - 8, center.y() - 8, 16, 16), start * 16, 100 * 16)
        p.setFont(self._font_bold)
        p.setPen(FG)
        label = "Transcribiendo…"
        if self._progress > 0:
            label += f" {int(self._progress * 100)} %"
        p.drawText(QRectF(r.left() + 40, r.top(), r.width() - 56, r.height()), Qt.AlignVCenter | Qt.AlignLeft,
                   label)

    def _paint_result(self, p: QPainter, r: QRectF) -> None:
        p.setFont(self._font_small)
        p.setPen(GREEN)
        head = "✓ Pegado y copiado" if self._pasted else "✓ Copiado al portapapeles"
        p.drawText(QRectF(r.left() + 18, r.top() + 8, r.width() - 36, 18), Qt.AlignLeft | Qt.AlignVCenter, head)

        p.setFont(self._font)
        p.setPen(FG)
        body = QRectF(r.left() + 18, r.top() + 30, r.width() - 36, r.height() - 30 - 38)
        option = QTextOption()
        option.setWrapMode(QTextOption.WordWrap)
        p.drawText(body, self._result, option)

        self._buttons = {}
        x = r.right() - 14
        p.setFont(self._font_small)
        fm = QFontMetrics(self._font_small)
        for key, label in (("close", "Cerrar"), ("open", "Abrir"), ("copy", "Copiar")):
            w = fm.horizontalAdvance(label) + 22
            rect = QRectF(x - w, r.bottom() - 32, w, 24)
            self._buttons[key] = rect
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 34 if key != "copy" else 60))
            p.drawRoundedRect(rect, 12, 12)
            p.setPen(FG)
            p.drawText(rect, Qt.AlignCenter, label)
            x -= w + 8

    def _paint_message(self, p: QPainter, r: QRectF) -> None:
        color = RED if self._message_error else AMBER
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(r.left() + 20, r.center().y()), 4, 4)
        p.setFont(self._font)
        p.setPen(FG)
        rect = QRectF(r.left() + 34, r.top(), r.width() - 50, r.height())
        p.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft,
                   QFontMetrics(self._font).elidedText(self._message, Qt.ElideRight, int(rect.width())))
