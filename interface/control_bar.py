"""Bottom overlay control bar with ambient-tinted Play button and volume slider."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.ambient import DEFAULT_AMBIENT_RGB, RGBColor
from interface.icons import make_icon
from interface.seek_bar import AmbientSeekBar
from utils.time_format import format_timestamp


class AmbientVolumeSlider(QWidget):
    """Compact horizontal volume slider painted with the live ambient color."""

    volume_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(92, 24)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._value = 100.0
        self._max_val = 100.0
        self._muted = False
        self._dragging = False
        self._ambient = RGBColor(*DEFAULT_AMBIENT_RGB)

    def set_ambient_color(self, color: RGBColor) -> None:
        self._ambient = color
        self.update()

    def set_max_value(self, max_val: float) -> None:
        self._max_val = max(100.0, float(max_val))
        self.update()

    def set_value(self, value: float, muted: bool = False) -> None:
        if not self._dragging:
            self._value = max(0.0, min(self._max_val, float(value)))
        self._muted = muted
        self.update()

    def _ratio_from_x(self, x: float) -> float:
        pad = 6.0
        w = max(1.0, self.width() - pad * 2.0)
        return max(0.0, min(1.0, (x - pad) / w))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._value = self._ratio_from_x(event.position().x()) * self._max_val
            self.update()
            self.volume_changed.emit(self._value)

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            self._value = self._ratio_from_x(event.position().x()) * self._max_val
            self.update()
            self.volume_changed.emit(self._value)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._value = self._ratio_from_x(event.position().x()) * self._max_val
            self.update()
            self.volume_changed.emit(self._value)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        pad = 6.0
        track_h = 3.8
        y = (self.height() - track_h) / 2.0
        rect = QRectF(pad, y, max(1.0, self.width() - pad * 2.0), track_h)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 62))
        p.drawRoundedRect(rect, 1.9, 1.9)

        ratio = 0.0 if self._muted else max(0.0, min(1.0, self._value / self._max_val))
        fill_w = rect.width() * ratio
        amb = QColor(self._ambient.r, self._ambient.g, self._ambient.b)
        if fill_w > 1.0:
            p.setBrush(amb)
            p.drawRoundedRect(QRectF(rect.left(), rect.top(), fill_w, track_h), 1.9, 1.9)

        cx = rect.left() + fill_w
        cy = rect.center().y()
        p.setBrush(QColor(255, 252, 248))
        p.drawEllipse(QPointF(cx, cy), 4.6, 4.6)


class AmbientPlayButton(QPushButton):
    """Circular frosted play/pause button with soft scene-reactive outer halo."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(48, 48)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self._paused = True
        self._hovered = False
        self._ambient = RGBColor(*DEFAULT_AMBIENT_RGB)
        self._play_pm = make_icon("play", "#FFFFFF", 20).pixmap(20, 20)
        self._pause_pm = make_icon("pause", "#FFFFFF", 20).pixmap(20, 20)

    def set_ambient_color(self, color: RGBColor) -> None:
        self._ambient = color
        self.update()

    def set_paused(self, paused: bool) -> None:
        paused_bool = bool(paused)
        if self._paused != paused_bool:
            self._paused = paused_bool
        self.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        amb = QColor(self._ambient.r, self._ambient.g, self._ambient.b)

        halo_r = 24.0
        halo = QRadialGradient(center, halo_r)
        halo.setColorAt(0.45, QColor(amb.red(), amb.green(), amb.blue(), 110 if self._hovered else 72))
        halo.setColorAt(1.0, QColor(amb.red(), amb.green(), amb.blue(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(center, halo_r, halo_r)

        btn_r = 18.5
        bg_alpha = 96 if self._hovered else 66
        p.setBrush(QColor(255, 255, 255, bg_alpha))
        p.setPen(QPen(QColor(amb.red(), amb.green(), amb.blue(), 190 if self._hovered else 145), 1.4))
        p.drawEllipse(center, btn_r, btn_r)

        pm = self._play_pm if self._paused else self._pause_pm
        dpr = pm.devicePixelRatio() or 1.0
        x = int(center.x() - pm.width() / (2.0 * dpr))
        y = int(center.y() - pm.height() / (2.0 * dpr))
        p.drawPixmap(x, y, pm)


class BottomControlBar(QWidget):
    """Minimal translucent bottom control dock with soft dark vignette backdrop."""

    prev_clicked = Signal()
    back10_clicked = Signal()
    play_clicked = Signal()
    fwd10_clicked = Signal()
    next_clicked = Signal()
    mute_clicked = Signal()
    volume_changed = Signal(float)
    subtitles_clicked = Signal()
    settings_clicked = Signal()
    fullscreen_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFixedHeight(98)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 10, 18, 12)
        root.setSpacing(6)

        self.seek_bar = AmbientSeekBar(self)
        self.seek_bar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        root.addWidget(self.seek_bar)

        row = QHBoxLayout()
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(8)

        # Left: timestamp + optional speed / A-B badges
        left_wrap = QWidget(self)
        left_wrap.setStyleSheet("background: transparent;")
        left_box = QHBoxLayout(left_wrap)
        left_box.setContentsMargins(0, 0, 0, 0)
        left_box.setSpacing(8)

        self._time_label = QLabel("00:00:00 / 00:00:00", left_wrap)
        self._time_label.setStyleSheet(
            "color: rgba(242, 244, 248, 0.92); font-size: 13px; font-weight: 500; background: transparent;"
        )
        self._speed_badge = QLabel("", left_wrap)
        self._speed_badge.setStyleSheet(
            "color: rgba(255, 255, 255, 0.90); background-color: rgba(255, 255, 255, 0.16);"
            "border-radius: 8px; padding: 2px 7px; font-size: 11px; font-weight: 600;"
        )
        self._speed_badge.hide()

        self._ab_badge = QLabel("", left_wrap)
        self._ab_badge.setStyleSheet(
            "color: rgba(255, 240, 210, 0.95); background-color: rgba(255, 255, 255, 0.18);"
            "border-radius: 8px; padding: 2px 7px; font-size: 11px; font-weight: 600;"
        )
        self._ab_badge.hide()

        left_box.addWidget(self._time_label)
        left_box.addWidget(self._speed_badge)
        left_box.addWidget(self._ab_badge)
        left_box.addStretch(1)

        # Center: transport controls
        center_box = QHBoxLayout()
        center_box.setSpacing(10)
        self._prev_btn = self._make_icon_btn("prev", "Previous chapter / Restart", 20)
        self._back10_btn = self._make_icon_btn("back10", "Back 10s (Left)", 22)
        self._play_btn = AmbientPlayButton(self)
        self._fwd10_btn = self._make_icon_btn("fwd10", "Forward 10s (Right)", 22)
        self._next_btn = self._make_icon_btn("next", "Next chapter / Frame step", 20)

        self._prev_btn.clicked.connect(self.prev_clicked)
        self._back10_btn.clicked.connect(self.back10_clicked)
        self._play_btn.clicked.connect(self.play_clicked)
        self._fwd10_btn.clicked.connect(self.fwd10_clicked)
        self._next_btn.clicked.connect(self.next_clicked)

        center_box.addWidget(self._prev_btn)
        center_box.addWidget(self._back10_btn)
        center_box.addWidget(self._play_btn)
        center_box.addWidget(self._fwd10_btn)
        center_box.addWidget(self._next_btn)

        # Right: volume + CC + settings + fullscreen
        right_wrap = QWidget(self)
        right_wrap.setStyleSheet("background: transparent;")
        right_box = QHBoxLayout(right_wrap)
        right_box.setContentsMargins(0, 0, 0, 0)
        right_box.setSpacing(6)
        right_box.addStretch(1)

        self._mute_btn = self._make_icon_btn("volume", "Mute (M)", 20)
        self.volume_slider = AmbientVolumeSlider(right_wrap)
        self.cc_btn = self._make_icon_btn("cc", "Subtitles (V)", 22)
        self.settings_btn = self._make_icon_btn("settings", "Audio, Speed & Video Settings", 20)
        self._fs_btn = self._make_icon_btn("fullscreen", "Fullscreen (F)", 20)

        self._mute_btn.clicked.connect(self.mute_clicked)
        self.volume_slider.volume_changed.connect(self.volume_changed)
        self.cc_btn.clicked.connect(self.subtitles_clicked)
        self.settings_btn.clicked.connect(self.settings_clicked)
        self._fs_btn.clicked.connect(self.fullscreen_clicked)

        right_box.addWidget(self._mute_btn)
        right_box.addWidget(self.volume_slider)
        right_box.addSpacing(4)
        right_box.addWidget(self.cc_btn)
        right_box.addWidget(self.settings_btn)
        right_box.addWidget(self._fs_btn)

        row.addWidget(left_wrap, 1)
        row.addLayout(center_box, 0)
        row.addWidget(right_wrap, 1)

        root.addLayout(row)

        self._cur_pos = 0.0
        self._cur_dur = 0.0

    def _make_icon_btn(self, icon_name: str, tooltip: str, size: int) -> QPushButton:
        btn = QPushButton(self)
        btn.setIcon(make_icon(icon_name, "#ECF0F5", size))
        btn.setIconSize(QSize(size, size))
        btn.setFixedSize(34, 34)
        btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            """
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 17px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.16);
            }
            """
        )
        return btn

    def set_ambient_color(self, color: RGBColor) -> None:
        self.seek_bar.set_ambient_color(color)
        self.volume_slider.set_ambient_color(color)
        self._play_btn.set_ambient_color(color)

    def update_time(self, position: float, duration: float) -> None:
        self._cur_pos = max(0.0, position)
        self._cur_dur = max(0.0, duration)
        self.seek_bar.set_duration(self._cur_dur)
        self.seek_bar.set_position(self._cur_pos)
        self._time_label.setText(
            f"{format_timestamp(self._cur_pos)} / {format_timestamp(self._cur_dur)}"
        )

    def set_paused(self, paused: bool) -> None:
        self._play_btn.set_paused(paused)

    def set_volume(self, value: float, muted: bool) -> None:
        self.volume_slider.set_value(value, muted)
        self._mute_btn.setIcon(make_icon("mute" if muted or value <= 0 else "volume", "#ECF0F5", 20))

    def set_speed(self, speed: float) -> None:
        if abs(speed - 1.0) < 0.01:
            self._speed_badge.hide()
        else:
            self._speed_badge.setText(f"{speed:.2g}x")
            self._speed_badge.show()

    def set_ab_loop(self, a_sec: float | None, b_sec: float | None) -> None:
        self.seek_bar.set_ab_loop(a_sec, b_sec)
        if a_sec is not None and b_sec is not None:
            self._ab_badge.setText("A-B")
            self._ab_badge.show()
        elif a_sec is not None:
            self._ab_badge.setText("A…")
            self._ab_badge.show()
        else:
            self._ab_badge.hide()

    def set_fullscreen(self, is_fs: bool) -> None:
        self._fs_btn.setIcon(make_icon("unfullscreen" if is_fs else "fullscreen", "#ECF0F5", 20))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(6, 8, 12, 0))
        grad.setColorAt(0.45, QColor(6, 8, 12, 95))
        grad.setColorAt(1.0, QColor(6, 8, 12, 170))
        p.fillRect(self.rect(), grad)
