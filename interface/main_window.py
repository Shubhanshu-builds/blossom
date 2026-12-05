"""Main frameless NOVA window orchestrating OpenGL video, ambient overlays, and shortcuts."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QWidget,
)

from core.ambient import AmbientColorTracker
from core.mpv_engine import NovaMpvEngine
from core.storage import NovaStorage
from core.thumbnails import ThumbnailCacheManager
from interface.control_bar import BottomControlBar
from interface.popups import (
    InfoListDialog,
    ResumeBanner,
    SettingsPopup,
    SubtitlePopup,
    build_shortcuts_rows,
)
from interface.seek_bar import SeekPreviewCard
from interface.top_bar import TopOverlayBar
from interface.video_widget import MpvVideoWidget
from interface.welcome_overlay import WelcomeOverlay
from utils.shortcuts import resolve_key_action
from utils.time_format import (
    AUDIO_EXTENSIONS,
    SUBTITLE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    is_audio_file,
    is_subtitle_file,
    is_video_file,
)


_EDGE_MARGIN = 7


class NovaMainWindow(QMainWindow):
    """Frameless, video-first single-file desktop player with ambient-reactive UI."""

    def __init__(self, initial_file: str | None = None) -> None:
        super().__init__()
        self.setObjectName("NovaMainWindow")
        self.setWindowTitle("NOVA")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowMinMaxButtonsHint
        )
        self.resize(1280, 720)
        self.setMinimumSize(640, 360)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet("QMainWindow#NovaMainWindow { background-color: #000000; }")

        self.storage = NovaStorage()
        self.engine = NovaMpvEngine(self)
        self.ambient = AmbientColorTracker()
        self.thumbnails = ThumbnailCacheManager(parent=self)

        # Central container holding video surface + floating overlays
        self._root = QWidget(self)
        self._root.setStyleSheet("background: transparent;")
        self._root.setMouseTracking(True)
        self.setCentralWidget(self._root)

        self.video_widget = MpvVideoWidget(self.engine, self._root)
        self.welcome = WelcomeOverlay(self._root)
        self.top_bar = TopOverlayBar(self._root)
        self.bottom_bar = BottomControlBar(self._root)
        self.preview_card = SeekPreviewCard(self._root)
        self.resume_banner = ResumeBanner(self._root)

        self._osd_label = QLabel("", self._root)
        self._osd_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._osd_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._osd_label.setStyleSheet(
            "background-color: rgba(16, 19, 26, 220); color: #F5F7FA;"
            "border: 1px solid rgba(255,255,255,36); border-radius: 10px;"
            "padding: 6px 14px; font-size: 13px; font-weight: 500;"
        )
        self._osd_label.hide()

        # In-window overlay panels (reliable dark background & smooth scrolling over OpenGL)
        self._sub_popup = SubtitlePopup(self.engine, self._root)
        self._settings_popup = SettingsPopup(self.engine, self._root)

        self._controls_visible = True
        self._pip_active = False
        self._normal_geometry = None
        self._last_hover_sec: float | None = None

        # Timers
        self._hide_timer = QTimer(self)
        self._hide_timer.setInterval(2600)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._auto_hide_controls)

        self._osd_timer = QTimer(self)
        self._osd_timer.setInterval(1800)
        self._osd_timer.setSingleShot(True)
        self._osd_timer.timeout.connect(self._osd_label.hide)

        self._sample_timer = QTimer(self)
        self._sample_timer.setInterval(800)
        self._sample_timer.timeout.connect(self.video_widget.sample_ambient)

        self._ambient_anim_timer = QTimer(self)
        self._ambient_anim_timer.setInterval(33)
        self._ambient_anim_timer.timeout.connect(self._step_ambient_color)
        self._ambient_anim_timer.start()

        self._save_timer = QTimer(self)
        self._save_timer.setInterval(5000)
        self._save_timer.timeout.connect(self._save_current_position)

        self._restore_saved_settings()
        self._connect_signals()
        self._refresh_recent()
        self._layout_overlays()

        self._root.installEventFilter(self)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

        if initial_file and Path(initial_file).is_file():
            QTimer.singleShot(120, lambda: self.open_path(initial_file))

    def _restore_saved_settings(self) -> None:
        vol_str = self.storage.get_setting("volume", "100")
        try:
            self.engine.set_volume(float(vol_str))
        except ValueError:
            self.engine.set_volume(100.0)
        self.bottom_bar.set_volume(float(self.engine.mpv.volume or 100.0), False)

    def _connect_signals(self) -> None:
        # Engine -> UI
        self.engine.position_changed.connect(self._on_pos_or_dur)
        self.engine.duration_changed.connect(self._on_pos_or_dur)
        self.engine.paused_changed.connect(self._on_paused_changed)
        self.engine.volume_changed.connect(self._on_volume_changed)
        self.engine.mute_changed.connect(self._on_mute_changed)
        self.engine.speed_changed.connect(self.bottom_bar.set_speed)
        self.engine.ab_loop_changed.connect(self.bottom_bar.set_ab_loop)
        self.engine.file_loaded.connect(self._on_file_loaded)
        self.engine.playback_stopped.connect(self._on_stopped)
        self.engine.osd_message.connect(self._show_osd)
        self.engine.error_occurred.connect(self._show_osd)

        # Ambient sampling
        self.video_widget.ambient_sampled.connect(self.ambient.set_target)
        self.video_widget.render_error.connect(self._show_osd)

        # Top bar
        self.top_bar.open_clicked.connect(self.open_file_dialog)
        self.top_bar.pip_clicked.connect(self.toggle_pip)
        self.top_bar.minimize_clicked.connect(self.showMinimized)
        self.top_bar.maximize_clicked.connect(self.toggle_maximize)
        self.top_bar.close_clicked.connect(self.close)

        # Welcome overlay
        self.welcome.open_file_clicked.connect(self.open_file_dialog)
        self.welcome.recent_file_clicked.connect(self.open_path)
        self.welcome.clear_recent_clicked.connect(self._clear_recent)

        # Bottom control bar
        self.bottom_bar.prev_clicked.connect(lambda: self.engine.step_chapter(-1))
        self.bottom_bar.back10_clicked.connect(lambda: self.engine.seek_relative(-10))
        self.bottom_bar.play_clicked.connect(self.engine.toggle_play)
        self.bottom_bar.fwd10_clicked.connect(lambda: self.engine.seek_relative(10))
        self.bottom_bar.next_clicked.connect(lambda: self.engine.step_chapter(1))
        self.bottom_bar.mute_clicked.connect(self.engine.toggle_mute)
        self.bottom_bar.volume_changed.connect(self.engine.set_volume)
        self.bottom_bar.subtitles_clicked.connect(self._open_subtitle_popup)
        self.bottom_bar.settings_clicked.connect(self._open_settings_popup)
        self.bottom_bar.fullscreen_clicked.connect(self.toggle_fullscreen)

        # Seek bar & hover preview
        self.bottom_bar.seek_bar.seek_requested.connect(self.engine.seek_absolute)
        self.bottom_bar.seek_bar.hover_time_changed.connect(self._on_seek_hover)
        self.bottom_bar.seek_bar.hover_ended.connect(self._on_seek_hover_end)
        self.thumbnails.thumbnail_updated.connect(self._on_thumbnail_ready)

        # Panels
        self._sub_popup.load_external_requested.connect(self.open_subtitle_dialog)
        self._sub_popup.closed.connect(self._reset_hide_timer)
        self._settings_popup.load_external_audio_requested.connect(self.open_audio_dialog)
        self._settings_popup.screenshot_requested.connect(self._take_screenshot)
        self._settings_popup.media_info_requested.connect(self.show_media_info)
        self._settings_popup.shortcuts_requested.connect(self.show_shortcuts)
        self._settings_popup.closed.connect(self._reset_hide_timer)

        # Resume prompt ("Ask every time")
        self.resume_banner.resume_chosen.connect(self.engine.seek_absolute)
        self.resume_banner.restart_chosen.connect(lambda: self.engine.seek_absolute(0.0))

    # ── Layout & Geometry ────────────────────────────────────────────

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_overlays()

    def _layout_overlays(self) -> None:
        w, h = self._root.width(), self._root.height()
        if w <= 0 or h <= 0:
            w, h = self.width(), self.height()
        self.video_widget.setGeometry(0, 0, w, h)
        self.welcome.setGeometry(0, 0, w, h)
        self.top_bar.setGeometry(0, 0, w, self.top_bar.height())
        self.bottom_bar.setGeometry(0, h - self.bottom_bar.height(), w, self.bottom_bar.height())

        if self.resume_banner.isVisible():
            self.resume_banner.adjustSize()
            bx = (w - self.resume_banner.width()) // 2
            self.resume_banner.move(max(12, bx), self.top_bar.height() + 12)

        if self._osd_label.isVisible():
            self._osd_label.adjustSize()
            self._osd_label.move((w - self._osd_label.width()) // 2, self.top_bar.height() + 16)

        if self._sub_popup.isVisible():
            self._sub_popup.show_above(self.bottom_bar.cc_btn)
        if self._settings_popup.isVisible():
            self._settings_popup.show_above(self.bottom_bar.settings_btn)

    # ── File Loading & Resume ────────────────────────────────────────

    def open_file_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(VIDEO_EXTENSIONS))
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Video",
            "",
            f"Video Files ({exts});;All Files (*.*)",
        )
        if path:
            self.open_path(path)

    def open_subtitle_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(SUBTITLE_EXTENSIONS))
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load External Subtitle",
            "",
            f"Subtitle Files ({exts});;All Files (*.*)",
        )
        if path:
            self.engine.load_external_subtitle(path)

    def open_audio_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(AUDIO_EXTENSIONS))
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load External Audio",
            "",
            f"Audio Files ({exts});;All Files (*.*)",
        )
        if path:
            self.engine.load_external_audio(path)

    def open_path(self, path: str) -> None:
        self._close_panels()
        self._save_current_position()
        self.resume_banner.hide()
        saved_pos = self.storage.get_resume_position(path)

        self.welcome.hide()
        self.top_bar.set_title(Path(path).name)
        self.thumbnails.set_file(path)
        self.bottom_bar.set_paused(False)
        self.engine.load_file(path)

        if saved_pos is not None:
            self.resume_banner.ask(saved_pos)
            self._layout_overlays()
        self._show_controls()
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def _on_file_loaded(self, path: str) -> None:
        self._sample_timer.start()
        self._save_timer.start()
        self.bottom_bar.set_paused(self.engine.is_paused())
        pos, dur = self.engine.get_position_and_duration()
        self.storage.save_position(path, pos, dur)
        self._refresh_recent()

    def _on_stopped(self) -> None:
        self._close_panels()
        self._save_current_position()
        self._sample_timer.stop()
        self._save_timer.stop()
        self.thumbnails.set_file(None)
        self.preview_card.hide()
        self.resume_banner.hide()
        self.top_bar.set_title(None)
        self.bottom_bar.update_time(0.0, 0.0)
        self.bottom_bar.set_paused(True)
        reset_c = self.ambient.reset()
        self.bottom_bar.set_ambient_color(reset_c)
        self.top_bar.set_ambient_color(reset_c)
        self.welcome.show()
        self._refresh_recent()
        self._show_controls()

    def _save_current_position(self) -> None:
        if self.engine.current_file:
            pos, dur = self.engine.get_position_and_duration()
            self.storage.save_position(self.engine.current_file, pos, dur)

    def _refresh_recent(self) -> None:
        self.welcome.set_recent_files(self.storage.get_recent_files(5))

    def _clear_recent(self) -> None:
        self.storage.clear_recent_files()
        self._refresh_recent()

    # ── Engine Event Handlers ────────────────────────────────────────

    def _on_pos_or_dur(self, _val: float) -> None:
        pos, dur = self.engine.get_position_and_duration()
        self.bottom_bar.update_time(pos, dur)

    def _on_paused_changed(self, paused: bool) -> None:
        self.bottom_bar.set_paused(paused)
        if paused:
            self._save_current_position()
            self._show_controls()
        else:
            self._reset_hide_timer()

    def _on_volume_changed(self, val: float) -> None:
        self.bottom_bar.volume_slider.set_max_value(150.0 if self.engine.volume_boost_enabled else 100.0)
        self.bottom_bar.set_volume(val, bool(self.engine.mpv.mute))
        self.storage.set_setting("volume", f"{val:.1f}")

    def _on_mute_changed(self, muted: bool) -> None:
        self.bottom_bar.set_volume(float(self.engine.mpv.volume or 0.0), muted)

    def _step_ambient_color(self) -> None:
        color, changed = self.ambient.step(0.033, tau_seconds=0.95)
        if changed:
            self.bottom_bar.set_ambient_color(color)
            self.top_bar.set_ambient_color(color)

    # ── Hover Thumbnail Preview ──────────────────────────────────────

    def _on_seek_hover(self, hover_sec: float, local_x: int) -> None:
        self._last_hover_sec = hover_sec
        _, dur = self.engine.get_position_and_duration()
        img = self.thumbnails.get_or_request(hover_sec)
        self.preview_card.set_preview(hover_sec, dur, img)

        seek_global_x = self.bottom_bar.seek_bar.mapTo(self._root, self.bottom_bar.seek_bar.rect().topLeft()).x()
        card_x = seek_global_x + local_x - (self.preview_card.width() // 2)
        card_x = max(12, min(self._root.width() - self.preview_card.width() - 12, card_x))
        card_y = self.bottom_bar.y() - self.preview_card.height() + 14
        self.preview_card.move(card_x, card_y)
        self.preview_card.show()
        self.preview_card.raise_()

    def _on_seek_hover_end(self) -> None:
        self._last_hover_sec = None
        self.preview_card.hide()

    def _on_thumbnail_ready(self, bucket_sec: int, image) -> None:
        if self._last_hover_sec is not None and self.thumbnails.bucket_for(self._last_hover_sec) == bucket_sec:
            _, dur = self.engine.get_position_and_duration()
            self.preview_card.set_preview(self._last_hover_sec, dur, image)

    # ── Panels & Dialogs ─────────────────────────────────────────────

    def _close_panels(self) -> None:
        self._sub_popup.close_panel()
        self._settings_popup.close_panel()

    def _open_subtitle_popup(self) -> None:
        if self._sub_popup.isVisible():
            self._sub_popup.close_panel()
            return
        self._settings_popup.close_panel()
        self._sub_popup.refresh()
        self._sub_popup.show_above(self.bottom_bar.cc_btn)

    def _open_settings_popup(self) -> None:
        if self._settings_popup.isVisible():
            self._settings_popup.close_panel()
            return
        self._sub_popup.close_panel()
        self._settings_popup.refresh()
        self._settings_popup.show_above(self.bottom_bar.settings_btn)

    def _take_screenshot(self) -> None:
        self.engine.capture_screenshot()

    def show_media_info(self) -> None:
        info = self.engine.get_media_info()
        rows = list(info.items()) if info else [("Status", "No video loaded")]
        InfoListDialog("Media Information", rows, self).exec()

    def show_shortcuts(self) -> None:
        InfoListDialog("Keyboard Shortcuts", build_shortcuts_rows(), self).exec()

    def _show_osd(self, text: str) -> None:
        if not text:
            return
        self._osd_label.setText(text)
        self._osd_label.adjustSize()
        self._osd_label.move(
            (self._root.width() - self._osd_label.width()) // 2,
            self.top_bar.height() + 16,
        )
        self._osd_label.show()
        self._osd_label.raise_()
        self._osd_timer.start()

    # ── Window Modes & Auto-Hide ─────────────────────────────────────

    def toggle_maximize(self) -> None:
        if self.isFullScreen():
            self.toggle_fullscreen()
        elif self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
            self.bottom_bar.set_fullscreen(False)
        else:
            self.showFullScreen()
            self.bottom_bar.set_fullscreen(True)
        self._show_controls()

    def toggle_pip(self) -> None:
        self._pip_active = not self._pip_active
        if self.isFullScreen():
            self.showNormal()
            self.bottom_bar.set_fullscreen(False)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self._pip_active)
        if self._pip_active:
            self._normal_geometry = self.geometry()
            self.resize(480, 270)
        elif self._normal_geometry is not None:
            self.setGeometry(self._normal_geometry)
        self.show()
        self.top_bar.set_pip_active(self._pip_active)
        self._show_osd("Picture-in-Picture ON" if self._pip_active else "Picture-in-Picture OFF")

    def _show_controls(self) -> None:
        self.unsetCursor()
        self.video_widget.unsetCursor()
        if not self._controls_visible:
            self._controls_visible = True
            self.top_bar.show()
            self.bottom_bar.show()
            self.top_bar.raise_()
            self.bottom_bar.raise_()
        self._reset_hide_timer()

    def _reset_hide_timer(self) -> None:
        if self.engine.current_file and not self.engine.is_paused():
            self._hide_timer.start()
        else:
            self._hide_timer.stop()

    def _auto_hide_controls(self) -> None:
        if not self.engine.current_file or self.engine.is_paused():
            return
        if self._sub_popup.isVisible() or self._settings_popup.isVisible():
            self._hide_timer.start()
            return
        if self.top_bar.underMouse() or self.bottom_bar.underMouse():
            self._hide_timer.start()
            return
        if self._controls_visible:
            self._controls_visible = False
            self.top_bar.hide()
            self.bottom_bar.hide()
            if self.isFullScreen():
                self.setCursor(Qt.CursorShape.BlankCursor)
                self.video_widget.setCursor(Qt.CursorShape.BlankCursor)

    # ── Events: Global Keys, Mouse, Resize Edges, Wheel, Drag-Drop ───

    def _handle_key_action(self, action: str) -> None:
        self._show_controls()
        handlers = {
            "open_file": self.open_file_dialog,
            "toggle_pip": self.toggle_pip,
            "toggle_play": self.engine.toggle_play,
            "stop": self.engine.stop,
            "seek_back_5": lambda: self.engine.seek_relative(-5),
            "seek_fwd_5": lambda: self.engine.seek_relative(5),
            "seek_back_10": lambda: self.engine.seek_relative(-10),
            "seek_fwd_10": lambda: self.engine.seek_relative(10),
            "volume_up": lambda: self.engine.adjust_volume(5),
            "volume_down": lambda: self.engine.adjust_volume(-5),
            "toggle_mute": self.engine.toggle_mute,
            "toggle_fullscreen": self.toggle_fullscreen,
            "escape": self._on_escape,
            "speed_down": lambda: self.engine.adjust_speed(-0.25),
            "speed_up": lambda: self.engine.adjust_speed(0.25),
            "speed_reset": lambda: self.engine.set_speed(1.0),
            "frame_forward": lambda: self.engine.frame_step(1),
            "frame_backward": lambda: self.engine.frame_step(-1),
            "ab_repeat": self.engine.cycle_ab_loop,
            "sub_next": lambda: self.engine.cycle_subtitle(1),
            "sub_prev": lambda: self.engine.cycle_subtitle(-1),
            "sub_delay_up": lambda: self.engine.adjust_subtitle_delay(0.1),
            "sub_delay_down": lambda: self.engine.adjust_subtitle_delay(-0.1),
            "audio_next": lambda: self.engine.cycle_audio(1),
            "audio_prev": lambda: self.engine.cycle_audio(-1),
            "audio_delay_down": lambda: self.engine.adjust_audio_delay(-0.05),
            "audio_delay_up": lambda: self.engine.adjust_audio_delay(0.05),
            "screenshot": self._take_screenshot,
            "media_info": self.show_media_info,
        }
        fn = handlers.get(action)
        if fn:
            fn()

    def _on_escape(self) -> None:
        if self._sub_popup.isVisible() or self._settings_popup.isVisible():
            self._close_panels()
        elif self.isFullScreen():
            self.toggle_fullscreen()

    def eventFilter(self, watched, event) -> bool:
        etype = event.type()
        if watched is self._root and etype == QEvent.Type.Resize:
            self._layout_overlays()
        elif etype == QEvent.Type.MouseMove:
            if self.isActiveWindow():
                self._show_controls()
        elif etype == QEvent.Type.MouseButtonPress:
            # Dismiss open overlay panel if clicking on video outside the panels/buttons
            if (self._sub_popup.isVisible() or self._settings_popup.isVisible()) and self.isActiveWindow():
                gpos = event.globalPosition().toPoint()
                inside_sub = self._sub_popup.isVisible() and self._sub_popup.rect().contains(self._sub_popup.mapFromGlobal(gpos))
                inside_set = self._settings_popup.isVisible() and self._settings_popup.rect().contains(self._settings_popup.mapFromGlobal(gpos))
                on_cc = self.bottom_bar.cc_btn.rect().contains(self.bottom_bar.cc_btn.mapFromGlobal(gpos))
                on_set = self.bottom_bar.settings_btn.rect().contains(self.bottom_bar.settings_btn.mapFromGlobal(gpos))
                if not (inside_sub or inside_set or on_cc or on_set):
                    self._close_panels()
        elif etype in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            # Only intercept when our main window is active (not inside InfoListDialog / FileDialog)
            if self.isActiveWindow() and QApplication.activeModalWidget() is None:
                action = resolve_key_action(event.key(), event.modifiers())
                if action is not None:
                    event.accept()
                    if etype == QEvent.Type.KeyPress:
                        self._handle_key_action(action)
                    return True
        return super().eventFilter(watched, event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self.isFullScreen() and not self.isMaximized():
            edges = self._hit_test_edges(event.position().toPoint())
            if edges:
                handle = self.windowHandle()
                if handle and handle.startSystemResize(edges):
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        self._show_controls()
        if not self.isFullScreen() and not self.isMaximized():
            edges = self._hit_test_edges(event.position().toPoint())
            if edges in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif edges in (Qt.Edge.RightEdge | Qt.Edge.TopEdge, Qt.Edge.LeftEdge | Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            elif edges in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif edges in (Qt.Edge.TopEdge, Qt.Edge.BottomEdge):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
        super().mouseMoveEvent(event)

    def _hit_test_edges(self, pos) -> Qt.Edge:
        edges = Qt.Edge(0)
        if pos.x() <= _EDGE_MARGIN:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - _EDGE_MARGIN:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= _EDGE_MARGIN:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - _EDGE_MARGIN:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.engine.current_file:
            if not self.top_bar.underMouse() and not self.bottom_bar.underMouse():
                self.toggle_fullscreen()

    def wheelEvent(self, event) -> None:
        if self._sub_popup.isVisible() or self._settings_popup.isVisible():
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta != 0:
            self.engine.adjust_volume(5.0 if delta > 0 else -5.0)
            self._show_controls()

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    p = url.toLocalFile()
                    if is_video_file(p) or is_subtitle_file(p) or is_audio_file(p):
                        event.acceptProposedAction()
                        return
        event.ignore()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            p = url.toLocalFile()
            if is_video_file(p):
                self.open_path(p)
                break
            if is_subtitle_file(p):
                self.engine.load_external_subtitle(p)
            elif is_audio_file(p):
                self.engine.load_external_audio(p)

    def closeEvent(self, event) -> None:
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        self._save_current_position()
        self._sample_timer.stop()
        self._ambient_anim_timer.stop()
        self._save_timer.stop()
        self.thumbnails.shutdown()
        self.video_widget.cleanup()
        self.engine.shutdown()
        super().closeEvent(event)
