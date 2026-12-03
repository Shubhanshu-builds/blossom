"""Ambient-reactive seeker bar with glowing thumb and hover thumbnail preview."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from core.ambient import DEFAULT_AMBIENT_RGB, RGBColor
from utils.time_format import format_timestamp


class SeekPreviewCard(QWidget):
    """Floating frosted preview card rendered above the hovered seeker position."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFixedSize(184, 134)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 14)
        layout.setSpacing(4)

        self._thumb_label = QLabel(self)
        self._thumb_label.setFixedSize(168, 95)
        self._thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_label.setStyleSheet(
            "background-color: rgba(18, 22, 30, 0.9); border-radius: 6px; color: rgba(255,255,255,0.45); font-size: 11px;"
        )
        self._thumb_label.setText("Preview")

        self._time_label = QLabel("00:00:00 / 00:00:00", self)
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._time_label.setStyleSheet(
            "color: rgba(242, 244, 248, 0.92); font-size: 11px; font-weight: 500; background: transparent;"
        )

        layout.addWidget(self._thumb_label)
        layout.addWidget(self._time_label)
        self.hide()

    def set_preview(self, hover_sec: float, duration_sec: float, image: QImage | None) -> None:
        self._time_label.setText(f"{format_timestamp(hover_sec)} / {format_timestamp(duration_sec)}")
        if image is not None and not image.isNull():
            from PySide6.QtGui import QPixmap

            scaled = image.scaled(
                self._thumb_label.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            # Round corners cleanly on pixmap
            rounded = QPixmap(self._thumb_label.size())
            rounded.fill(Qt.GlobalColor.transparent)
            p = QPainter(rounded)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, rounded.width(), rounded.height()), 6.0, 6.0)
            p.setClipPath(clip)
            x_off = (rounded.width() - scaled.width()) // 2
            y_off = (rounded.height() - scaled.height()) // 2
            p.drawImage(x_off, y_off, scaled)
            p.end()
            self._thumb_label.setPixmap(rounded)
        else:
            self._thumb_label.clear()
            self._thumb_label.setText(format_timestamp(hover_sec))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        card_rect = QRectF(1, 1, self.width() - 2, self.height() - 10)
        path = QPainterPath()
        path.addRoundedRect(card_rect, 9.0, 9.0)

        # Pointer caret
        cx = self.width() / 2.0
        bottom = card_rect.bottom()
        caret = QPainterPath()
        caret.moveTo(cx - 6.0, bottom)
        caret.lineTo(cx, bottom + 7.0)
        caret.lineTo(cx + 6.0, bottom)
        caret.closeSubpath()
        path = path.united(caret)

        p.fillPath(path, QColor(20, 23, 30, 224))
        p.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        p.drawPath(path)


class AmbientSeekBar(QWidget):
    """Interactive timeline slider whose fill and glow follow the live ambient color."""

    seek_requested = Signal(float)  # target seconds
    hover_time_changed = Signal(float, int)  # (hover_sec, local_x)
    hover_ended = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFixedHeight(26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._duration: float = 0.0
        self._position: float = 0.0
        self._ab_a: float | None = None
        self._ab_b: float | None = None
        self._hovered: bool = False
        self._dragging: bool = False
        self._hover_ratio: float = 0.0
        self._ambient = RGBColor(*DEFAULT_AMBIENT_RGB)

    def set_ambient_color(self, color: RGBColor) -> None:
        self._ambient = color
        self.update()

    def set_duration(self, duration: float) -> None:
        self._duration = max(0.0, float(duration))
        self.update()

    def set_position(self, position: float) -> None:
        if not self._dragging:
            self._position = max(0.0, float(position))
            self.update()

    def set_ab_loop(self, a_sec: float | None, b_sec: float | None) -> None:
        self._ab_a = a_sec
        self._ab_b = b_sec
        self.update()

    def _track_rect(self) -> QRectF:
        pad_x = 10.0
        track_h = 5.0 if (self._hovered or self._dragging) else 3.8
        y = (self.height() - track_h) / 2.0
        return QRectF(pad_x, y, max(1.0, self.width() - pad_x * 2.0), track_h)

    def _ratio_from_x(self, x: float) -> float:
        rect = self._track_rect()
        return max(0.0, min(1.0, (x - rect.left()) / rect.width()))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._duration > 0:
            self._dragging = True
            ratio = self._ratio_from_x(event.position().x())
            self._position = ratio * self._duration
            self.update()
            self.seek_requested.emit(self._position)

    def mouseMoveEvent(self, event) -> None:
        self._hovered = True
        ratio = self._ratio_from_x(event.position().x())
        self._hover_ratio = ratio
        if self._dragging and self._duration > 0:
            self._position = ratio * self._duration
            self.seek_requested.emit(self._position)
        if self._duration > 0:
            self.hover_time_changed.emit(ratio * self._duration, int(event.position().x()))
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            if self._duration > 0:
                ratio = self._ratio_from_x(event.position().x())
                self._position = ratio * self._duration
                self.seek_requested.emit(self._position)
            self.update()

    def leaveEvent(self, _event) -> None:
        self._hovered = False
        self.hover_ended.emit()
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self._track_rect()
        radius = rect.height() / 2.0

        # Background rail
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 58))
        p.drawRoundedRect(rect, radius, radius)

        if self._duration <= 0:
            return

        progress = max(0.0, min(1.0, self._position / self._duration))
        fill_w = rect.width() * progress
        amb = QColor(self._ambient.r, self._ambient.g, self._ambient.b)

        # Hover ghost highlight
        if self._hovered:
            hover_w = rect.width() * self._hover_ratio
            p.setBrush(QColor(255, 255, 255, 42))
            p.drawRoundedRect(QRectF(rect.left(), rect.top(), hover_w, rect.height()), radius, radius)

        # Soft ambient glow behind played track
        if fill_w > 1.0:
            glow_rect = QRectF(rect.left(), rect.top() - 3.0, fill_w, rect.height() + 6.0)
            p.setBrush(QColor(amb.red(), amb.green(), amb.blue(), 58))
            p.drawRoundedRect(glow_rect, radius + 3.0, radius + 3.0)

            grad = QLinearGradient(rect.left(), 0, rect.left() + fill_w, 0)
            grad.setColorAt(0.0, QColor(amb.red(), amb.green(), amb.blue(), 195))
            grad.setColorAt(1.0, amb.lighter(115))
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(rect.left(), rect.top(), fill_w, rect.height()), radius, radius)

        # A-B loop range markers
        if self._ab_a is not None:
            ax = rect.left() + rect.width() * max(0.0, min(1.0, self._ab_a / self._duration))
            p.setBrush(QColor(255, 255, 255, 210))
            p.drawRoundedRect(QRectF(ax - 1.5, rect.top() - 4.0, 3.0, rect.height() + 8.0), 1.5, 1.5)
        if self._ab_b is not None:
            bx = rect.left() + rect.width() * max(0.0, min(1.0, self._ab_b / self._duration))
            p.setBrush(QColor(255, 255, 255, 210))
            p.drawRoundedRect(QRectF(bx - 1.5, rect.top() - 4.0, 3.0, rect.height() + 8.0), 1.5, 1.5)

        # Glowing circular thumb
        thumb_cx = rect.left() + fill_w
        thumb_cy = rect.center().y()
        halo_r = 12.0 if (self._hovered or self._dragging) else 9.5
        halo = QRadialGradient(QPointF(thumb_cx, thumb_cy), halo_r)
        halo.setColorAt(0.0, QColor(amb.red(), amb.green(), amb.blue(), 180))
        halo.setColorAt(0.55, QColor(amb.red(), amb.green(), amb.blue(), 70))
        halo.setColorAt(1.0, QColor(amb.red(), amb.green(), amb.blue(), 0))
        p.setBrush(halo)
        p.drawEllipse(QPointF(thumb_cx, thumb_cy), halo_r, halo_r)

        dot_r = 6.2 if (self._hovered or self._dragging) else 4.8
        p.setBrush(QColor(255, 252, 248))
        p.drawEllipse(QPointF(thumb_cx, thumb_cy), dot_r, dot_r)
