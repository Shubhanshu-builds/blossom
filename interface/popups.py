"""In-window dark frosted panels for Subtitles, Audio/Playback/Video Settings, Resume, and Info."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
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


_PANEL_QSS = """
QWidget {
    background: transparent;
}
QLabel.section {
    color: rgba(255, 255, 255, 140);
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.7px;
    padding-top: 4px;
    background: transparent;
}
QLabel.rowText {
    color: rgba(242, 245, 250, 238);
    font-size: 12px;
    background: transparent;
}
QPushButton.tabBtn {
    color: rgba(232, 237, 245, 185);
    background-color: rgba(255, 255, 255, 14);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton.tabBtn:hover {
    background-color: rgba(255, 255, 255, 30);
    color: #FFFFFF;
}
QPushButton.tabBtn[active="true"] {
    background-color: rgba(255, 255, 255, 52);
    border-color: rgba(255, 255, 255, 110);
    color: #FFFFFF;
}
QPushButton.item {
    text-align: left;
    color: rgba(240, 244, 250, 235);
    background-color: rgba(255, 255, 255, 8);
    border: none;
    border-radius: 7px;
    padding: 6px 10px;
    font-size: 12px;
}
QPushButton.item:hover {
    background-color: rgba(255, 255, 255, 28);
}
QPushButton.item[active="true"] {
    background-color: rgba(255, 255, 255, 48);
    font-weight: 600;
    color: #FFFFFF;
}
QPushButton.pill {
    color: rgba(240, 244, 250, 238);
    background-color: rgba(255, 255, 255, 22);
    border: 1px solid rgba(255, 255, 255, 28);
    border-radius: 7px;
    padding: 5px 9px;
    font-size: 11.5px;
}
QPushButton.pill:hover {
    background-color: rgba(255, 255, 255, 44);
}
QPushButton.pill[active="true"] {
    background-color: rgba(255, 255, 255, 68);
    border-color: rgba(255, 255, 255, 130);
    font-weight: 600;
    color: #FFFFFF;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollBar:vertical {
    background: rgba(255, 255, 255, 10);
    width: 6px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 65);
    border-radius: 3px;
    min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


def _make_divider() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet("background-color: rgba(255, 255, 255, 24); max-height: 1px; border: none;")
    return line


def _section_label(text: str) -> QLabel:
    lbl = QLabel(text.upper())
    lbl.setProperty("class", "section")
    return lbl


def _repolish(btn: QPushButton) -> None:
    btn.style().unpolish(btn)
    btn.style().polish(btn)


def _make_btn(text: str, css_class: str, cb) -> QPushButton:
    btn = QPushButton(text)
    btn.setProperty("class", css_class)
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(cb)
    return btn


class _BaseOverlayPanel(QWidget):
    """In-window dark card overlay painted reliably over QOpenGLWidget (no DWM Popup bugs)."""

    closed = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setStyleSheet(_PANEL_QSS)
        self.setMouseTracking(True)
        self.hide()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 14.0, 14.0)
        p.fillPath(path, QColor(14, 17, 24, 242))
        p.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        p.drawPath(path)

    def show_above(self, anchor: QWidget) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        anchor_top_right = anchor.mapTo(parent, anchor.rect().topRight())
        x = anchor_top_right.x() - self.width()
        y = anchor_top_right.y() - self.height() - 12
        x = max(12, min(parent.width() - self.width() - 12, x))
        y = max(54, y)
        self.move(x, y)
        self.show()
        self.raise_()

    def close_panel(self) -> None:
        if self.isVisible():
            self.hide()
            self.closed.emit()


class SubtitlePopup(_BaseOverlayPanel):
    """Subtitles track selector, external loader, delay, size, color, position & encoding."""

    load_external_requested = Signal()

    def __init__(self, engine: NovaMpvEngine, parent: QWidget) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setFixedWidth(315)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(7)

        header = QHBoxLayout()
        header.addWidget(_section_label("Subtitles"))
        header.addStretch(1)
        close_btn = _make_btn("×", "pill", self.close_panel)
        close_btn.setFixedSize(24, 24)
        header.addWidget(close_btn)
        outer.addLayout(header)

        # Scrollable track list
        track_scroll = QScrollArea(self)
        track_scroll.setWidgetResizable(True)
        track_scroll.setMaximumHeight(140)
        track_scroll.viewport().setAutoFillBackground(False)
        track_scroll.viewport().setStyleSheet("background: transparent;")
        track_host = QWidget()
        self._tracks_box = QVBoxLayout(track_host)
        self._tracks_box.setContentsMargins(0, 0, 4, 0)
        self._tracks_box.setSpacing(3)
        track_scroll.setWidget(track_host)
        outer.addWidget(track_scroll)

        outer.addWidget(_make_btn("Load external subtitle...", "item", lambda: (self.close_panel(), self.load_external_requested.emit())))
        outer.addWidget(_make_divider())
        outer.addWidget(_section_label("Style & Timing"))

        # Delay row
        delay_row = QHBoxLayout()
        delay_lbl = QLabel("Delay")
        delay_lbl.setProperty("class", "rowText")
        self._delay_val = QLabel("0.0s")
        self._delay_val.setProperty("class", "rowText")
        delay_row.addWidget(delay_lbl)
        delay_row.addStretch(1)
        delay_row.addWidget(_make_btn("-0.1s", "pill", lambda: self._adj_delay(-0.1)))
        delay_row.addWidget(self._delay_val)
        delay_row.addWidget(_make_btn("+0.1s", "pill", lambda: self._adj_delay(0.1)))
        delay_row.addWidget(_make_btn("Reset", "pill", self._reset_style))
        outer.addLayout(delay_row)

        # Size + Position row
        size_row = QHBoxLayout()
        size_lbl = QLabel("Size")
        size_lbl.setProperty("class", "rowText")
        self._size_val = QLabel("100%")
        self._size_val.setProperty("class", "rowText")
        size_row.addWidget(size_lbl)
        size_row.addStretch(1)
        size_row.addWidget(_make_btn("−", "pill", lambda: self._adj_scale(-0.1)))
        size_row.addWidget(self._size_val)
        size_row.addWidget(_make_btn("+", "pill", lambda: self._adj_scale(0.1)))
        size_row.addSpacing(6)
        size_row.addWidget(_make_btn("Up", "pill", lambda: self._adj_pos(-5)))
        size_row.addWidget(_make_btn("Down", "pill", lambda: self._adj_pos(5)))
        outer.addLayout(size_row)

        # Color row
        color_row = QHBoxLayout()
        color_lbl = QLabel("Color")
        color_lbl.setProperty("class", "rowText")
        color_row.addWidget(color_lbl)
        color_row.addStretch(1)
        self._color_btns: dict[str, QPushButton] = {}
        for name, hex_c in SUBTITLE_COLOR_PRESETS:
            swatch = QPushButton()
            swatch.setFixedSize(22, 22)
            swatch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            swatch.setToolTip(name)
            swatch.setCursor(Qt.CursorShape.PointingHandCursor)
            swatch.setStyleSheet(
                f"background-color: {hex_c}; border-radius: 11px; border: 2px solid rgba(255,255,255,120);"
            )
            swatch.clicked.connect(lambda _=False, c=hex_c: self._set_color(c))
            self._color_btns[hex_c] = swatch
            color_row.addWidget(swatch)
        outer.addLayout(color_row)

        # Encoding inline pills (no native QComboBox popup over OpenGL!)
        outer.addWidget(_section_label("Encoding"))
        enc_grid = QGridLayout()
        enc_grid.setSpacing(4)
        self._enc_btns: dict[str, QPushButton] = {}
        short_names = {
            "auto": "Auto",
            "utf-8": "UTF-8",
            "cp1252": "Win-1252",
            "cp1251": "Win-1251",
            "cp932": "Shift-JIS",
            "iso-8859-1": "Latin-1",
        }
        for idx, (_label, code) in enumerate(SUBTITLE_ENCODINGS):
            btn = _make_btn(short_names.get(code, code), "pill", lambda _=False, c=code: self._set_encoding(c))
            self._enc_btns[code] = btn
            enc_grid.addWidget(btn, idx // 3, idx % 3)
        outer.addLayout(enc_grid)

    def _adj_delay(self, delta: float) -> None:
        self.engine.adjust_subtitle_delay(delta)
        self._sync_values()

    def _reset_style(self) -> None:
        self.engine.reset_subtitle_style()
        self._sync_values()

    def _adj_scale(self, delta: float) -> None:
        cur = float(getattr(self.engine.mpv, "sub_scale", 1.0) or 1.0)
        self.engine.set_subtitle_scale(cur + delta)
        self._sync_values()

    def _adj_pos(self, delta: int) -> None:
        cur = int(getattr(self.engine.mpv, "sub_pos", 100) or 100)
        self.engine.set_subtitle_position(cur + delta)

    def _set_color(self, hex_c: str) -> None:
        self.engine.set_subtitle_color(hex_c)
        self._sync_values()

    def _set_encoding(self, code: str) -> None:
        self.engine.set_subtitle_encoding(code)
        self._sync_values()

    def _sync_values(self) -> None:
        delay = float(getattr(self.engine.mpv, "sub_delay", 0.0) or 0.0)
        scale = float(getattr(self.engine.mpv, "sub_scale", 1.0) or 1.0)
        self._delay_val.setText(f"{delay:+.1f}s")
        self._size_val.setText(f"{int(round(scale * 100))}%")

        cur_enc = str(getattr(self.engine.mpv, "sub_codepage", "auto") or "auto")
        for code, btn in self._enc_btns.items():
            btn.setProperty("active", code == cur_enc)
            _repolish(btn)

    def refresh(self) -> None:
        while self._tracks_box.count():
            item = self._tracks_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cur_sid = self.engine.current_subtitle_id()
        tracks = self.engine.get_subtitle_tracks()

        off_btn = _make_btn("✓  Off" if cur_sid is None else "    Off", "item", lambda: (self.engine.set_subtitle_track(None), self.close_panel()))
        off_btn.setProperty("active", cur_sid is None)
        self._tracks_box.addWidget(off_btn)

        for track in tracks:
            active = track.track_id == cur_sid
            prefix = "✓  " if active else "    "
            btn = _make_btn(prefix + track.display_label, "item", lambda _=False, tid=track.track_id: (self.engine.set_subtitle_track(tid), self.close_panel()))
            btn.setProperty("active", active)
            self._tracks_box.addWidget(btn)

        if not tracks:
            none_lbl = QLabel("No embedded subtitle tracks")
            none_lbl.setStyleSheet("color: rgba(255,255,255,120); font-size: 11.5px; padding: 4px 8px; background: transparent;")
            self._tracks_box.addWidget(none_lbl)

        self._sync_values()


class SettingsPopup(_BaseOverlayPanel):
    """Tabbed Audio, Playback & Video settings panel — zero scrolling needed for controls."""

    load_external_audio_requested = Signal()
    screenshot_requested = Signal()
    media_info_requested = Signal()
    shortcuts_requested = Signal()

    def __init__(self, engine: NovaMpvEngine, parent: QWidget) -> None:
        super().__init__(parent)
        self.engine = engine
        self.setFixedWidth(340)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(10)

        # Header tab bar (Audio | Playback | Video | Close)
        tab_row = QHBoxLayout()
        tab_row.setSpacing(6)
        self._tab_btns: list[QPushButton] = []
        for idx, name in enumerate(("Audio", "Playback", "Video")):
            btn = _make_btn(name, "tabBtn", lambda _=False, i=idx: self._switch_tab(i))
            self._tab_btns.append(btn)
            tab_row.addWidget(btn, 1)
        close_btn = _make_btn("×", "pill", self.close_panel)
        close_btn.setFixedSize(26, 26)
        tab_row.addWidget(close_btn)
        outer.addLayout(tab_row)

        self._stack = QStackedWidget(self)
        outer.addWidget(self._stack)

        # ── Tab 0: Audio ─────────────────────────────────────────────
        audio_page = QWidget()
        al = QVBoxLayout(audio_page)
        al.setContentsMargins(0, 2, 0, 0)
        al.setSpacing(7)

        al.addWidget(_section_label("Audio Track"))
        audio_scroll = QScrollArea()
        audio_scroll.setWidgetResizable(True)
        audio_scroll.setMaximumHeight(130)
        audio_scroll.viewport().setAutoFillBackground(False)
        audio_scroll.viewport().setStyleSheet("background: transparent;")
        audio_host = QWidget()
        self._audio_box = QVBoxLayout(audio_host)
        self._audio_box.setContentsMargins(0, 0, 4, 0)
        self._audio_box.setSpacing(3)
        audio_scroll.setWidget(audio_host)
        al.addWidget(audio_scroll)

        al.addWidget(_make_btn("Load external audio...", "item", lambda: (self.close_panel(), self.load_external_audio_requested.emit())))
        al.addWidget(_make_divider())

        adelay_row = QHBoxLayout()
        lbl = QLabel("Audio Delay")
        lbl.setProperty("class", "rowText")
        self._adelay_val = QLabel("0.00s")
        self._adelay_val.setProperty("class", "rowText")
        adelay_row.addWidget(lbl)
        adelay_row.addStretch(1)
        adelay_row.addWidget(_make_btn("-50ms", "pill", lambda: self._adj_adelay(-0.05)))
        adelay_row.addWidget(self._adelay_val)
        adelay_row.addWidget(_make_btn("+50ms", "pill", lambda: self._adj_adelay(0.05)))
        al.addLayout(adelay_row)

        self._boost_btn = _make_btn("Volume Boost (up to 150%)", "pill", self._toggle_boost)
        al.addWidget(self._boost_btn)

        al.addWidget(_section_label("Output Device"))
        self._dev_scroll = QScrollArea()
        self._dev_scroll.setWidgetResizable(True)
        self._dev_scroll.setMaximumHeight(92)
        self._dev_scroll.viewport().setAutoFillBackground(False)
        self._dev_scroll.viewport().setStyleSheet("background: transparent;")
        dev_host = QWidget()
        self._dev_box = QVBoxLayout(dev_host)
        self._dev_box.setContentsMargins(0, 0, 4, 0)
        self._dev_box.setSpacing(3)
        self._dev_scroll.setWidget(dev_host)
        al.addWidget(self._dev_scroll)

        # ── Tab 1: Playback ──────────────────────────────────────────
        play_page = QWidget()
        pl = QVBoxLayout(play_page)
        pl.setContentsMargins(0, 2, 0, 0)
        pl.setSpacing(8)

        pl.addWidget(_section_label("Playback Speed"))
        speed_grid = QGridLayout()
        speed_grid.setSpacing(5)
        self._speed_btns: dict[float, QPushButton] = {}
        for idx, spd in enumerate(SPEED_PRESETS):
            btn = _make_btn(f"{spd:.2g}x", "pill", lambda _=False, s=spd: self._set_speed(s))
            self._speed_btns[spd] = btn
            speed_grid.addWidget(btn, idx // 3, idx % 3)
        pl.addLayout(speed_grid)

        pl.addWidget(_make_divider())
        pl.addWidget(_section_label("Loop & Navigation"))
        pl.addWidget(_make_btn("A-B Repeat  (L)", "pill", self.engine.cycle_ab_loop))

        frame_row = QHBoxLayout()
        frame_row.addWidget(_make_btn("Frame −1  (,)", "pill", lambda: self.engine.frame_step(-1)))
        frame_row.addWidget(_make_btn("Frame +1  (.)", "pill", lambda: self.engine.frame_step(1)))
        pl.addLayout(frame_row)

        pl.addWidget(_make_divider())
        pl.addWidget(_make_btn("Keyboard Shortcuts", "item", lambda: (self.close_panel(), self.shortcuts_requested.emit())))
        pl.addStretch(1)

        # ── Tab 2: Video ─────────────────────────────────────────────
        vid_page = QWidget()
        vl = QVBoxLayout(vid_page)
        vl.setContentsMargins(0, 2, 0, 0)
        vl.setSpacing(7)

        vl.addWidget(_section_label("Aspect Ratio"))
        aspect_row = QHBoxLayout()
        aspect_row.setSpacing(4)
        self._aspect_btns: dict[str, QPushButton] = {}
        for name, val in ASPECT_RATIOS:
            b = _make_btn(name, "pill", lambda _=False, v=val: self._set_aspect(v))
            self._aspect_btns[val] = b
            aspect_row.addWidget(b)
        vl.addLayout(aspect_row)

        vl.addWidget(_section_label("Crop"))
        crop_row = QHBoxLayout()
        crop_row.setSpacing(4)
        self._crop_btns: dict[str, QPushButton] = {}
        for name, val in CROP_PRESETS:
            b = _make_btn(name, "pill", lambda _=False, v=val: self._set_crop(v))
            self._crop_btns[val] = b
            crop_row.addWidget(b)
        vl.addLayout(crop_row)

        vl.addWidget(_make_divider())
        vl.addWidget(_section_label("Processing & Capture"))
        tools_grid = QGridLayout()
        tools_grid.setSpacing(5)
        self._deint_btn = _make_btn("Deinterlace", "pill", self._toggle_deint)
        self._hw_btn = _make_btn("HW Accel", "pill", self._toggle_hw)
        tools_grid.addWidget(_make_btn("Rotate 90°", "pill", self.engine.rotate_video), 0, 0)
        tools_grid.addWidget(self._deint_btn, 0, 1)
        tools_grid.addWidget(self._hw_btn, 1, 0)
        tools_grid.addWidget(_make_btn("Screenshot (Shift+S)", "pill", lambda: (self.close_panel(), self.screenshot_requested.emit())), 1, 1)
        vl.addLayout(tools_grid)
        vl.addWidget(_make_btn("Media Information  (I)", "item", lambda: (self.close_panel(), self.media_info_requested.emit())))
        vl.addStretch(1)

        self._stack.addWidget(audio_page)
        self._stack.addWidget(play_page)
        self._stack.addWidget(vid_page)
        self._switch_tab(0)

    def _switch_tab(self, index: int) -> None:
        self._stack.setCurrentIndex(index)
        for i, btn in enumerate(self._tab_btns):
            btn.setProperty("active", i == index)
            _repolish(btn)
        self.adjustSize()
        if self.isVisible():
            parent = self.parentWidget()
            if parent:
                y = min(self.y(), parent.height() - self.height() - 108)
                self.move(self.x(), max(54, y))

    def _adj_adelay(self, delta: float) -> None:
        self.engine.adjust_audio_delay(delta)
        self._sync_values()

    def _set_speed(self, spd: float) -> None:
        self.engine.set_speed(spd)
        self._sync_values()

    def _toggle_boost(self) -> None:
        self.engine.set_volume_boost(not self.engine.volume_boost_enabled)
        self._sync_values()

    def _set_aspect(self, val: str) -> None:
        self.engine.set_aspect_ratio(val)
        self._sync_values()

    def _set_crop(self, val: str) -> None:
        self.engine.set_crop(val)
        self._sync_values()

    def _toggle_deint(self) -> None:
        self.engine.toggle_deinterlace()
        self._sync_values()

    def _toggle_hw(self) -> None:
        self.engine.toggle_hwdec()
        self._sync_values()

    def _sync_values(self) -> None:
        delay = float(getattr(self.engine.mpv, "audio_delay", 0.0) or 0.0)
        self._adelay_val.setText(f"{delay:+.2f}s")

        cur_spd = float(getattr(self.engine.mpv, "speed", 1.0) or 1.0)
        for spd, btn in self._speed_btns.items():
            btn.setProperty("active", abs(cur_spd - spd) < 0.01)
            _repolish(btn)

        cur_aspect = str(getattr(self.engine.mpv, "video_aspect_override", "-1") or "-1")
        for val, btn in self._aspect_btns.items():
            btn.setProperty("active", cur_aspect == val)
            _repolish(btn)

        cur_crop = str(getattr(self.engine.mpv, "video_crop", "") or "")
        for val, btn in self._crop_btns.items():
            btn.setProperty("active", cur_crop == val)
            _repolish(btn)

        self._boost_btn.setProperty("active", self.engine.volume_boost_enabled)
        self._deint_btn.setProperty("active", bool(getattr(self.engine.mpv, "deinterlace", False)))
        hw = str(getattr(self.engine.mpv, "hwdec", "auto-safe") or "no") != "no"
        self._hw_btn.setProperty("active", hw)
        for b in (self._boost_btn, self._deint_btn, self._hw_btn):
            _repolish(b)

    def refresh(self) -> None:
        while self._audio_box.count():
            item = self._audio_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cur_aid = self.engine.current_audio_id()
        tracks = self.engine.get_audio_tracks()

        off_btn = _make_btn("✓  Disable audio" if cur_aid is None else "    Disable audio", "item", lambda: (self.engine.set_audio_track(None), self.close_panel()))
        off_btn.setProperty("active", cur_aid is None)
        self._audio_box.addWidget(off_btn)

        for track in tracks:
            active = track.track_id == cur_aid
            prefix = "✓  " if active else "    "
            btn = _make_btn(prefix + track.display_label, "item", lambda _=False, tid=track.track_id: (self.engine.set_audio_track(tid), self.close_panel()))
            btn.setProperty("active", active)
            self._audio_box.addWidget(btn)

        while self._dev_box.count():
            item = self._dev_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cur_dev = str(getattr(self.engine.mpv, "audio_device", "auto") or "auto")
        for name, desc in self.engine.get_audio_devices():
            active = name == cur_dev
            btn = _make_btn(("✓  " if active else "    ") + desc, "item", lambda _=False, n=name: (self.engine.set_audio_device(n), self.refresh()))
            btn.setProperty("active", active)
            self._dev_box.addWidget(btn)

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
                background-color: rgba(16, 19, 27, 240);
                border: 1px solid rgba(255, 255, 255, 42);
                border-radius: 12px;
            }
            QLabel {
                color: rgba(242, 245, 250, 240);
                font-size: 12.5px;
                border: none;
                background: transparent;
            }
            QPushButton {
                background-color: rgba(255, 255, 255, 28);
                color: #F2F5FA;
                border: 1px solid rgba(255, 255, 255, 36);
                border-radius: 7px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 52);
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

        for b in (self._resume_btn, self._start_btn, self._close_btn):
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)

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
        self.setMinimumWidth(400)
        self.setStyleSheet(
            """
            QDialog {
                background-color: #12151E;
                color: #ECEFF4;
            }
            QLabel.key {
                color: rgba(255, 255, 255, 150);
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
                border: 1px solid rgba(255, 255, 255, 36);
                border-radius: 8px;
                padding: 6px 18px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 44);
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
