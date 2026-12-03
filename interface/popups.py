"""Frosted popup menus for Subtitles, Audio/Video Settings, Resume prompt, and Info."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.mpv_engine import (
    ASPECT_RATIOS,
    CROP_PRESETS,
    SPEED_PRESETS,
    SUBTITLE_COLOR_PRESETS,
    SUBTITLE_ENCODINGS,
    NovaMpvEngine,
)
from utils.shortcuts import SHORTCUTS
from utils.time_format import format_timestamp


_POPUP_QSS = """
QFrame#NovaPopup {
    background-color: rgba(18, 21, 28, 240);
    border: 1px solid rgba(255, 255, 255, 34);
    border-radius: 14px;
}
QLabel.section {
    color: rgba(255, 255, 255, 130);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.6px;
    padding-top: 6px;
}
QLabel.rowText {
    color: rgba(240, 243, 248, 230);
    font-size: 12px;
}
QPushButton.item {
    text-align: left;
    color: rgba(240, 243, 248, 230);
    background: transparent;
    border: none;
    border-radius: 7px;
    padding: 6px 10px;
    font-size: 12.5px;
}
QPushButton.item:hover {
    background-color: rgba(255, 255, 255, 24);
}
QPushButton.item[active="true"] {
    background-color: rgba(255, 255, 255, 38);
    font-weight: 600;
}
QPushButton.pill {
    color: rgba(240, 243, 248, 235);
    background-color: rgba(255, 255, 255, 22);
    border: 1px solid rgba(255, 255, 255, 24);
    border-radius: 7px;
    padding: 4px 9px;
    font-size: 11.5px;
}
QPushButton.pill:hover {
    background-color: rgba(255, 255, 255, 40);
}
QPushButton.pill[active="true"] {
    background-color: rgba(255, 255, 255, 65);
    border-color: rgba(255, 255, 255, 110);
    font-weight: 600;
}
QComboBox {
    background-color: rgba(255, 255, 255, 20);
    color: rgba(240, 243, 248, 235);
    border: 1px solid rgba(255, 255, 255, 30);
    border-radius: 7px;
    padding: 4px 8px;
    font-size: 12px;
}
QComboBox QAbstractItemView {
    background-color: #161922;
    color: #F0F3F8;
    selection-background-color: rgba(255, 255, 255, 38);
}
"""


def _make_divider() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet("background-color: rgba(255, 255, 255, 22); max-height: 1px; border: none;")
    return line


def _section_label(text: str) -> QLabel:
    lbl = QLabel(text.upper())
    lbl.setProperty("class", "section")
    return lbl


class _BasePopup(QFrame):
    """Frameless auto-dismissing popup anchored above a control button."""

    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("NovaPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(_POPUP_QSS)

    def hideEvent(self, event) -> None:
        self.closed.emit()
        super().hideEvent(event)

    def show_above(self, anchor: QWidget) -> None:
        self.adjustSize()
        global_pos = anchor.mapToGlobal(anchor.rect().topRight())
        x = global_pos.x() - self.width()
        y = global_pos.y() - self.height() - 12
        screen = anchor.screen()
        if screen:
            avail = screen.availableGeometry()
            x = max(avail.left() + 8, min(avail.right() - self.width() - 8, x))
            y = max(avail.top() + 8, y)
        self.move(x, y)
        self.show()


class SubtitlePopup(_BasePopup):
    """Subtitles track selector, external loader, delay, size, color, position & encoding."""

    load_external_requested = Signal()

    def __init__(self, engine: NovaMpvEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setFixedWidth(290)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 12)
        outer.setSpacing(6)

        outer.addWidget(_section_label("Subtitles"))
        self._tracks_box = QVBoxLayout()
        self._tracks_box.setSpacing(2)
        outer.addLayout(self._tracks_box)

        load_btn = QPushButton("Load external subtitle...")
        load_btn.setProperty("class", "item")
        load_btn.clicked.connect(lambda: (self.hide(), self.load_external_requested.emit()))
        outer.addWidget(load_btn)

        outer.addWidget(_make_divider())
        outer.addWidget(_section_label("Subtitle Adjustments"))

        # Delay row
        delay_row = QHBoxLayout()
        delay_lbl = QLabel("Delay")
        delay_lbl.setProperty("class", "rowText")
        self._delay_val = QLabel("0.0s")
        self._delay_val.setProperty("class", "rowText")
        btn_m = self._pill("-0.1s", lambda: self._adj_delay(-0.1))
        btn_p = self._pill("+0.1s", lambda: self._adj_delay(0.1))
        btn_r = self._pill("Reset", self._reset_delay)
        delay_row.addWidget(delay_lbl)
        delay_row.addStretch(1)
        delay_row.addWidget(btn_m)
        delay_row.addWidget(self._delay_val)
        delay_row.addWidget(btn_p)
        delay_row.addWidget(btn_r)
        outer.addLayout(delay_row)

        # Size row
        size_row = QHBoxLayout()
        size_lbl = QLabel("Size")
        size_lbl.setProperty("class", "rowText")
        self._size_val = QLabel("100%")
        self._size_val.setProperty("class", "rowText")
        size_row.addWidget(size_lbl)
        size_row.addStretch(1)
        size_row.addWidget(self._pill("−", lambda: self._adj_scale(-0.1)))
        size_row.addWidget(self._size_val)
        size_row.addWidget(self._pill("+", lambda: self._adj_scale(0.1)))
        outer.addLayout(size_row)

        # Position row
        pos_row = QHBoxLayout()
        pos_lbl = QLabel("Position")
        pos_lbl.setProperty("class", "rowText")
        pos_row.addWidget(pos_lbl)
        pos_row.addStretch(1)
        pos_row.addWidget(self._pill("Up", lambda: self._adj_pos(-5)))
        pos_row.addWidget(self._pill("Down", lambda: self._adj_pos(5)))
        outer.addLayout(pos_row)

        # Color row
        color_row = QHBoxLayout()
        color_lbl = QLabel("Color")
        color_lbl.setProperty("class", "rowText")
        color_row.addWidget(color_lbl)
        color_row.addStretch(1)
        for name, hex_c in SUBTITLE_COLOR_PRESETS:
            swatch = QPushButton()
            swatch.setFixedSize(20, 20)
            swatch.setToolTip(name)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setStyleSheet(
                f"background-color: {hex_c}; border-radius: 10px; border: 1px solid rgba(255,255,255,110);"
            )
            swatch.clicked.connect(lambda _=False, c=hex_c: self.engine.set_subtitle_color(c))
            color_row.addWidget(swatch)
        outer.addLayout(color_row)

        # Encoding row
        enc_row = QHBoxLayout()
        enc_lbl = QLabel("Encoding")
        enc_lbl.setProperty("class", "rowText")
        self._enc_combo = QComboBox()
        for label, code in SUBTITLE_ENCODINGS:
            self._enc_combo.addItem(label, code)
        self._enc_combo.currentIndexChanged.connect(self._on_encoding_changed)
        enc_row.addWidget(enc_lbl)
        enc_row.addWidget(self._enc_combo, 1)
        outer.addLayout(enc_row)

    def _pill(self, text: str, cb) -> QPushButton:
        btn = QPushButton(text)
        btn.setProperty("class", "pill")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(cb)
        return btn

    def _adj_delay(self, delta: float) -> None:
        self.engine.adjust_subtitle_delay(delta)
        self._sync_values()

    def _reset_delay(self) -> None:
        self.engine.mpv.sub_delay = 0.0
        self._sync_values()

    def _adj_scale(self, delta: float) -> None:
        cur = float(getattr(self.engine.mpv, "sub_scale", 1.0) or 1.0)
        self.engine.set_subtitle_scale(cur + delta)
        self._sync_values()

    def _adj_pos(self, delta: int) -> None:
        cur = int(getattr(self.engine.mpv, "sub_pos", 100) or 100)
        self.engine.set_subtitle_position(cur + delta)

    def _on_encoding_changed(self) -> None:
        code = self._enc_combo.currentData()
        if code:
            self.engine.set_subtitle_encoding(str(code))

    def _sync_values(self) -> None:
        delay = float(getattr(self.engine.mpv, "sub_delay", 0.0) or 0.0)
        scale = float(getattr(self.engine.mpv, "sub_scale", 1.0) or 1.0)
        self._delay_val.setText(f"{delay:+.1f}s")
        self._size_val.setText(f"{int(round(scale * 100))}%")

    def refresh(self) -> None:
        while self._tracks_box.count():
            item = self._tracks_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cur_sid = self.engine.current_subtitle_id()
        tracks = self.engine.get_subtitle_tracks()

        off_btn = QPushButton("✓  Off" if cur_sid is None else "    Off")
        off_btn.setProperty("class", "item")
        off_btn.setProperty("active", cur_sid is None)
        off_btn.clicked.connect(lambda: (self.engine.set_subtitle_track(None), self.hide()))
        self._tracks_box.addWidget(off_btn)

        for track in tracks:
            active = track.track_id == cur_sid
            prefix = "✓  " if active else "    "
            btn = QPushButton(prefix + track.display_label)
            btn.setProperty("class", "item")
            btn.setProperty("active", active)
            btn.clicked.connect(lambda _=False, tid=track.track_id: (self.engine.set_subtitle_track(tid), self.hide()))
            self._tracks_box.addWidget(btn)

        if not tracks:
            none_lbl = QLabel("No embedded subtitle tracks")
            none_lbl.setStyleSheet("color: rgba(255,255,255,110); font-size: 11.5px; padding: 3px 10px;")
            self._tracks_box.addWidget(none_lbl)

        self._sync_values()


class SettingsPopup(_BasePopup):
    """Audio tracks, audio delay/device, playback speed, A-B repeat, and video controls."""

    load_external_audio_requested = Signal()
    screenshot_requested = Signal()
    media_info_requested = Signal()
    shortcuts_requested = Signal()

    def __init__(self, engine: NovaMpvEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setFixedWidth(320)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMaximumHeight(460)
        scroll.setStyleSheet("background: transparent;")

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(4, 2, 4, 4)
        layout.setSpacing(6)

        # Audio section
        layout.addWidget(_section_label("Audio Track"))
        self._audio_box = QVBoxLayout()
        self._audio_box.setSpacing(2)
        layout.addLayout(self._audio_box)

        ext_audio = QPushButton("Load external audio...")
        ext_audio.setProperty("class", "item")
        ext_audio.clicked.connect(lambda: (self.hide(), self.load_external_audio_requested.emit()))
        layout.addWidget(ext_audio)

        # Audio delay & boost
        adelay_row = QHBoxLayout()
        lbl = QLabel("Audio Delay")
        lbl.setProperty("class", "rowText")
        self._adelay_val = QLabel("0.00s")
        self._adelay_val.setProperty("class", "rowText")
        adelay_row.addWidget(lbl)
        adelay_row.addStretch(1)
        adelay_row.addWidget(self._pill("-50ms", lambda: self._adj_adelay(-0.05)))
        adelay_row.addWidget(self._adelay_val)
        adelay_row.addWidget(self._pill("+50ms", lambda: self._adj_adelay(0.05)))
        layout.addLayout(adelay_row)

        dev_row = QHBoxLayout()
        dev_lbl = QLabel("Device")
        dev_lbl.setProperty("class", "rowText")
        self._dev_combo = QComboBox()
        self._dev_combo.currentIndexChanged.connect(self._on_device_changed)
        dev_row.addWidget(dev_lbl)
        dev_row.addWidget(self._dev_combo, 1)
        layout.addLayout(dev_row)

        self._boost_btn = QPushButton("Volume Boost (up to 150%)")
        self._boost_btn.setProperty("class", "pill")
        self._boost_btn.clicked.connect(self._toggle_boost)
        layout.addWidget(self._boost_btn)

        layout.addWidget(_make_divider())
        layout.addWidget(_section_label("Playback Speed"))
        speed_grid = QGridLayout()
        speed_grid.setSpacing(4)
        self._speed_btns: dict[float, QPushButton] = {}
        for idx, spd in enumerate(SPEED_PRESETS):
            btn = self._pill(f"{spd:.2g}x", lambda _=False, s=spd: self._set_speed(s))
            self._speed_btns[spd] = btn
            speed_grid.addWidget(btn, idx // 5, idx % 5)
        layout.addLayout(speed_grid)

        layout.addWidget(_make_divider())
        layout.addWidget(_section_label("Video & Tools"))

        aspect_row = QHBoxLayout()
        a_lbl = QLabel("Aspect")
        a_lbl.setProperty("class", "rowText")
        self._aspect_combo = QComboBox()
        for name, val in ASPECT_RATIOS:
            self._aspect_combo.addItem(name, val)
        self._aspect_combo.currentIndexChanged.connect(
            lambda: self.engine.set_aspect_ratio(str(self._aspect_combo.currentData()))
        )
        aspect_row.addWidget(a_lbl)
        aspect_row.addWidget(self._aspect_combo, 1)

        c_lbl = QLabel("Crop")
        c_lbl.setProperty("class", "rowText")
        self._crop_combo = QComboBox()
        for name, val in CROP_PRESETS:
            self._crop_combo.addItem(name, val)
        self._crop_combo.currentIndexChanged.connect(
            lambda: self.engine.set_crop(str(self._crop_combo.currentData()))
        )
        aspect_row.addWidget(c_lbl)
        aspect_row.addWidget(self._crop_combo, 1)
        layout.addLayout(aspect_row)

        tools_grid = QGridLayout()
        tools_grid.setSpacing(5)
        tools_grid.addWidget(self._pill("A-B Repeat (L)", self.engine.cycle_ab_loop), 0, 0)
        tools_grid.addWidget(self._pill("Rotate 90°", self.engine.rotate_video), 0, 1)
        self._deint_btn = self._pill("Deinterlace", self._toggle_deint)
        self._hw_btn = self._pill("HW Accel", self._toggle_hw)
        tools_grid.addWidget(self._deint_btn, 1, 0)
        tools_grid.addWidget(self._hw_btn, 1, 1)
        tools_grid.addWidget(self._pill("Screenshot", lambda: (self.hide(), self.screenshot_requested.emit())), 2, 0)
        tools_grid.addWidget(self._pill("Media Info (I)", lambda: (self.hide(), self.media_info_requested.emit())), 2, 1)
        layout.addLayout(tools_grid)

        shortcuts_btn = self._pill("Keyboard Shortcuts", lambda: (self.hide(), self.shortcuts_requested.emit()))
        layout.addWidget(shortcuts_btn)

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def _pill(self, text: str, cb) -> QPushButton:
        btn = QPushButton(text)
        btn.setProperty("class", "pill")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(cb)
        return btn

    def _adj_adelay(self, delta: float) -> None:
        self.engine.adjust_audio_delay(delta)
        self._sync_values()

    def _set_speed(self, spd: float) -> None:
        self.engine.set_speed(spd)
        self._sync_values()

    def _toggle_boost(self) -> None:
        self.engine.set_volume_boost(not self.engine.volume_boost_enabled)
        self._sync_values()

    def _toggle_deint(self) -> None:
        self.engine.toggle_deinterlace()
        self._sync_values()

    def _toggle_hw(self) -> None:
        self.engine.toggle_hwdec()
        self._sync_values()

    def _on_device_changed(self) -> None:
        dev = self._dev_combo.currentData()
        if dev:
            self.engine.set_audio_device(str(dev))

    def _sync_values(self) -> None:
        delay = float(getattr(self.engine.mpv, "audio_delay", 0.0) or 0.0)
        self._adelay_val.setText(f"{delay:+.2f}s")
        cur_spd = float(getattr(self.engine.mpv, "speed", 1.0) or 1.0)
        for spd, btn in self._speed_btns.items():
            btn.setProperty("active", abs(cur_spd - spd) < 0.01)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self._boost_btn.setProperty("active", self.engine.volume_boost_enabled)
        self._deint_btn.setProperty("active", bool(getattr(self.engine.mpv, "deinterlace", False)))
        hw = str(getattr(self.engine.mpv, "hwdec", "auto-safe") or "no") != "no"
        self._hw_btn.setProperty("active", hw)
        for b in (self._boost_btn, self._deint_btn, self._hw_btn):
            b.style().unpolish(b)
            b.style().polish(b)

    def refresh(self) -> None:
        while self._audio_box.count():
            item = self._audio_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cur_aid = self.engine.current_audio_id()
        tracks = self.engine.get_audio_tracks()

        off_btn = QPushButton("✓  Disable audio" if cur_aid is None else "    Disable audio")
        off_btn.setProperty("class", "item")
        off_btn.setProperty("active", cur_aid is None)
        off_btn.clicked.connect(lambda: (self.engine.set_audio_track(None), self.hide()))
        self._audio_box.addWidget(off_btn)

        for track in tracks:
            active = track.track_id == cur_aid
            prefix = "✓  " if active else "    "
            btn = QPushButton(prefix + track.display_label)
            btn.setProperty("class", "item")
            btn.setProperty("active", active)
            btn.clicked.connect(lambda _=False, tid=track.track_id: (self.engine.set_audio_track(tid), self.hide()))
            self._audio_box.addWidget(btn)

        self._dev_combo.blockSignals(True)
        self._dev_combo.clear()
        cur_dev = str(getattr(self.engine.mpv, "audio_device", "auto") or "auto")
        for name, desc in self.engine.get_audio_devices():
            self._dev_combo.addItem(desc, name)
            if name == cur_dev:
                self._dev_combo.setCurrentIndex(self._dev_combo.count() - 1)
        self._dev_combo.blockSignals(False)
        self._sync_values()


class ResumeBanner(QFrame):
    """Non-intrusive frosted banner asking whether to resume from last position."""

    resume_chosen = Signal(float)
    restart_chosen = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._target_sec = 0.0
        self.setStyleSheet(
            """
            QFrame {
                background-color: rgba(18, 21, 28, 232);
                border: 1px solid rgba(255, 255, 255, 36);
                border-radius: 12px;
            }
            QLabel {
                color: rgba(242, 245, 250, 235);
                font-size: 12.5px;
                border: none;
                background: transparent;
            }
            QPushButton {
                background-color: rgba(255, 255, 255, 26);
                color: #F2F5FA;
                border: 1px solid rgba(255, 255, 255, 32);
                border-radius: 7px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 50);
            }
            """
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 12, 9)
        layout.setSpacing(10)

        self._msg = QLabel("Resume playback?", self)
        self._resume_btn = QPushButton("Resume", self)
        self._start_btn = QPushButton("Start over", self)
        self._close_btn = QPushButton("×", self)
        self._close_btn.setFixedWidth(28)

        self._resume_btn.clicked.connect(self._on_resume)
        self._start_btn.clicked.connect(self._on_restart)
        self._close_btn.clicked.connect(self.hide)

        layout.addWidget(self._msg)
        layout.addWidget(self._resume_btn)
        layout.addWidget(self._start_btn)
        layout.addWidget(self._close_btn)
        self.hide()

    def ask(self, position_sec: float) -> None:
        self._target_sec = position_sec
        self._msg.setText(f"Watched until {format_timestamp(position_sec)} — resume?")
        self.adjustSize()
        self.show()

    def _on_resume(self) -> None:
        self.hide()
        self.resume_chosen.emit(self._target_sec)

    def _on_restart(self) -> None:
        self.hide()
        self.restart_chosen.emit()


class InfoListDialog(QDialog):
    """Dark frosted key/value modal dialog for Media Info and Keyboard Shortcuts."""

    def __init__(self, title: str, rows: list[tuple[str, str]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(380)
        self.setStyleSheet(
            """
            QDialog {
                background-color: #14171F;
                color: #ECEFF4;
            }
            QLabel.key {
                color: rgba(255, 255, 255, 145);
                font-size: 12px;
                font-weight: 600;
            }
            QLabel.val {
                color: #F2F5FA;
                font-size: 12.5px;
            }
            QPushButton {
                background-color: rgba(255, 255, 255, 24);
                color: #F2F5FA;
                border: 1px solid rgba(255, 255, 255, 34);
                border-radius: 8px;
                padding: 6px 18px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 42);
            }
            """
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(7)
        for idx, (k, v) in enumerate(rows):
            kl = QLabel(k)
            kl.setProperty("class", "key")
            vl = QLabel(v)
            vl.setProperty("class", "val")
            vl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(kl, idx, 0)
            grid.addWidget(vl, idx, 1)
        root.addLayout(grid)

        close_btn = QPushButton("Close", self)
        close_btn.clicked.connect(self.accept)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)


def build_shortcuts_rows() -> list[tuple[str, str]]:
    return [(s.keys, s.description) for s in SHORTCUTS]
