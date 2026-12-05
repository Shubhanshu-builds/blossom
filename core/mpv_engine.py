"""libmpv playback engine wrapper with Qt signals for thread-safe UI updates."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import mpv
from PySide6.QtCore import QObject, Signal

from core.tracks import MediaTrack, cycle_track_id, parse_mpv_tracks


ASPECT_RATIOS = [
    ("Auto", "-1"),
    ("16:9", "16:9"),
    ("4:3", "4:3"),
    ("21:9", "21:9"),
    ("1:1", "1:1"),
]

CROP_PRESETS = [
    ("None", ""),
    ("16:9", "16:9"),
    ("4:3", "4:3"),
    ("2.35:1", "2.35:1"),
]

SPEED_PRESETS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0]

SUBTITLE_COLOR_PRESETS = [
    ("White", "#FFFFFF"),
    ("Warm Yellow", "#FFE57F"),
    ("Soft Cyan", "#80DEEA"),
    ("Amber", "#FFB74D"),
]

SUBTITLE_ENCODINGS = [
    ("Auto", "auto"),
    ("UTF-8", "utf-8"),
    ("Windows-1252 (Western)", "cp1252"),
    ("Windows-1251 (Cyrillic)", "cp1251"),
    ("Shift-JIS (Japanese)", "cp932"),
    ("ISO-8859-1", "iso-8859-1"),
]


class NovaMpvEngine(QObject):
    """High-level controller over python-mpv using vo='libmpv'."""

    position_changed = Signal(float)
    duration_changed = Signal(float)
    paused_changed = Signal(bool)
    volume_changed = Signal(float)
    mute_changed = Signal(bool)
    speed_changed = Signal(float)
    tracks_changed = Signal()
    file_loaded = Signal(str)
    playback_stopped = Signal()
    eof_reached = Signal(bool)
    ab_loop_changed = Signal(object, object)  # (a_sec | None, b_sec | None)
    osd_message = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.mpv = mpv.MPV(
            vo="libmpv",
            hwdec="auto-safe",
            keep_open="yes",
            idle="yes",
            sub_auto="fuzzy",
            volume_max=150,
            input_default_bindings=False,
            input_vo_keyboard=False,
            osc=False,
        )
        self.current_file: str | None = None
        self._ab_a: float | None = None
        self._ab_b: float | None = None
        self._volume_boost: bool = False
        self._setup_observers()

    def _setup_observers(self) -> None:
        @self.mpv.property_observer("time-pos")
        def _on_time(_name: str, val: Any) -> None:
            if val is not None:
                self.position_changed.emit(float(val))

        @self.mpv.property_observer("duration")
        def _on_duration(_name: str, val: Any) -> None:
            if val is not None:
                self.duration_changed.emit(float(val))

        @self.mpv.property_observer("pause")
        def _on_pause(_name: str, val: Any) -> None:
            if val is not None:
                self.paused_changed.emit(bool(val))

        @self.mpv.property_observer("volume")
        def _on_volume(_name: str, val: Any) -> None:
            if val is not None:
                self.volume_changed.emit(float(val))

        @self.mpv.property_observer("mute")
        def _on_mute(_name: str, val: Any) -> None:
            if val is not None:
                self.mute_changed.emit(bool(val))

        @self.mpv.property_observer("speed")
        def _on_speed(_name: str, val: Any) -> None:
            if val is not None:
                self.speed_changed.emit(float(val))

        @self.mpv.property_observer("track-list")
        def _on_tracks(_name: str, _val: Any) -> None:
            self.tracks_changed.emit()

        @self.mpv.property_observer("eof-reached")
        def _on_eof(_name: str, val: Any) -> None:
            if val is not None:
                is_eof = bool(val)
                self.eof_reached.emit(is_eof)
                if is_eof:
                    self.paused_changed.emit(True)

        @self.mpv.event_callback("file-loaded")
        def _on_loaded(_event: Any) -> None:
            if self.current_file:
                self.file_loaded.emit(self.current_file)
            self.paused_changed.emit(self.is_paused())
            self.tracks_changed.emit()

    # ── File & Transport ─────────────────────────────────────────────

    def load_file(self, path: str, start_seconds: float | None = None) -> None:
        self.current_file = str(Path(path))
        self.clear_ab_loop(silent=True)
        try:
            if start_seconds and start_seconds > 0:
                self.mpv.start = f"{start_seconds:.2f}"
            else:
                self.mpv.start = "none"
            self.mpv.pause = False
            self.mpv.play(self.current_file)
        except Exception as exc:
            self.error_occurred.emit(f"Could not open file: {exc}")

    def stop(self) -> None:
        self.clear_ab_loop(silent=True)
        try:
            self.mpv.command("stop")
        except Exception:
            pass
        self.current_file = None
        self.playback_stopped.emit()

    def toggle_play(self) -> None:
        if not self.current_file:
            return
        if bool(getattr(self.mpv, "eof_reached", False)):
            self.seek_absolute(0.0)
            self.mpv.pause = False
            self.paused_changed.emit(False)
            return
        new_paused = not bool(getattr(self.mpv, "pause", False))
        self.mpv.pause = new_paused
        self.paused_changed.emit(new_paused)

    def set_paused(self, paused: bool) -> None:
        if self.current_file:
            self.mpv.pause = paused
            self.paused_changed.emit(bool(paused))

    def is_paused(self) -> bool:
        if bool(getattr(self.mpv, "eof_reached", False)):
            return True
        return bool(getattr(self.mpv, "pause", True))

    def seek_relative(self, delta_seconds: float) -> None:
        if not self.current_file:
            return
        try:
            self.mpv.command("seek", delta_seconds, "relative")
            sign = "+" if delta_seconds >= 0 else ""
            self.osd_message.emit(f"Seek {sign}{int(delta_seconds)}s")
        except Exception:
            pass

    def seek_absolute(self, position_seconds: float) -> None:
        if not self.current_file:
            return
        try:
            self.mpv.command("seek", max(0.0, position_seconds), "absolute")
        except Exception:
            pass

    def frame_step(self, direction: int = 1) -> None:
        if not self.current_file:
            return
        try:
            cmd = "frame-step" if direction >= 0 else "frame-back-step"
            self.mpv.command(cmd)
            self.osd_message.emit("Frame +1" if direction >= 0 else "Frame -1")
        except Exception:
            pass

    def step_chapter(self, delta: int) -> None:
        if not self.current_file:
            return
        chapters = getattr(self.mpv, "chapter_list", None) or []
        if chapters:
            cur = getattr(self.mpv, "chapter", 0) or 0
            nxt = max(0, min(len(chapters) - 1, int(cur) + delta))
            try:
                self.mpv.chapter = nxt
                self.osd_message.emit(f"Chapter {nxt + 1}/{len(chapters)}")
                return
            except Exception:
                pass
        if delta < 0:
            self.seek_absolute(0.0)
            self.osd_message.emit("Restarted")
        else:
            self.frame_step(1)

    # ── Volume & Speed ───────────────────────────────────────────────

    def set_volume(self, value: float) -> None:
        limit = 150.0 if self._volume_boost else 100.0
        clamped = max(0.0, min(limit, float(value)))
        self.mpv.volume = clamped
        if clamped > 0 and bool(self.mpv.mute):
            self.mpv.mute = False

    def adjust_volume(self, delta: float) -> None:
        cur = float(getattr(self.mpv, "volume", 100.0) or 0.0)
        self.set_volume(cur + delta)
        self.osd_message.emit(f"Volume {int(round(float(self.mpv.volume)))}%")

    def toggle_mute(self) -> None:
        self.mpv.mute = not bool(self.mpv.mute)
        self.osd_message.emit("Muted" if self.mpv.mute else f"Volume {int(round(float(self.mpv.volume)))}%")

    def set_volume_boost(self, enabled: bool) -> None:
        self._volume_boost = bool(enabled)
        if not enabled and float(getattr(self.mpv, "volume", 100.0) or 0.0) > 100.0:
            self.mpv.volume = 100.0
        self.osd_message.emit("Volume boost (150%) ON" if enabled else "Volume boost OFF")

    @property
    def volume_boost_enabled(self) -> bool:
        return self._volume_boost

    def set_speed(self, speed: float) -> None:
        clamped = max(0.25, min(4.0, round(float(speed), 2)))
        self.mpv.speed = clamped
        self.osd_message.emit(f"Speed {clamped:.2g}x")

    def adjust_speed(self, delta: float) -> None:
        cur = float(getattr(self.mpv, "speed", 1.0) or 1.0)
        self.set_speed(cur + delta)

    # ── A-B Repeat ───────────────────────────────────────────────────

    def cycle_ab_loop(self) -> None:
        if not self.current_file:
            return
        pos = float(getattr(self.mpv, "time_pos", 0.0) or 0.0)
        if self._ab_a is None:
            self._ab_a = pos
            self.mpv.ab_loop_a = pos
            self.osd_message.emit(f"A-B Loop: A set ({pos:.1f}s)")
        elif self._ab_b is None:
            if pos <= self._ab_a + 0.2:
                self.osd_message.emit("Point B must be after Point A")
                return
            self._ab_b = pos
            self.mpv.ab_loop_b = pos
            self.osd_message.emit(f"A-B Loop active ({self._ab_a:.1f}s – {self._ab_b:.1f}s)")
        else:
            self.clear_ab_loop()
            return
        self.ab_loop_changed.emit(self._ab_a, self._ab_b)

    def clear_ab_loop(self, silent: bool = False) -> None:
        self._ab_a = None
        self._ab_b = None
        try:
            self.mpv.ab_loop_a = "no"
            self.mpv.ab_loop_b = "no"
        except Exception:
            pass
        self.ab_loop_changed.emit(None, None)
        if not silent:
            self.osd_message.emit("A-B Loop cleared")

    # ── Subtitles ────────────────────────────────────────────────────

    def get_subtitle_tracks(self) -> list[MediaTrack]:
        return parse_mpv_tracks(getattr(self.mpv, "track_list", None), "sub")

    def current_subtitle_id(self) -> int | None:
        sid = getattr(self.mpv, "sid", None)
        return int(sid) if isinstance(sid, int) and not isinstance(sid, bool) else None

    def set_subtitle_track(self, track_id: int | None) -> None:
        self.mpv.sid = track_id if track_id is not None else "no"
        self.tracks_changed.emit()
        if track_id is None:
            self.osd_message.emit("Subtitles: Off")
        else:
            label = next((t.display_label for t in self.get_subtitle_tracks() if t.track_id == track_id), f"Track {track_id}")
            self.osd_message.emit(f"Subtitle: {label}")

    def cycle_subtitle(self, step: int = 1) -> None:
        nxt = cycle_track_id(self.get_subtitle_tracks(), self.current_subtitle_id(), step=step)
        self.set_subtitle_track(nxt)

    def load_external_subtitle(self, path: str) -> None:
        if not self.current_file:
            return
        try:
            self.mpv.command("sub-add", path, "select")
            self.tracks_changed.emit()
            self.osd_message.emit(f"Loaded subtitle: {Path(path).name}")
        except Exception as exc:
            self.error_occurred.emit(f"Failed to load subtitle: {exc}")

    def adjust_subtitle_delay(self, delta_sec: float) -> None:
        cur = float(getattr(self.mpv, "sub_delay", 0.0) or 0.0)
        new_val = round(cur + delta_sec, 2)
        self.mpv.sub_delay = new_val
        self.osd_message.emit(f"Subtitle delay: {new_val:+.2f}s")

    def set_subtitle_scale(self, scale: float) -> None:
        self.mpv.sub_ass_override = "force"
        self.mpv.sub_scale = max(0.4, min(2.5, float(scale)))
        self.osd_message.emit(f"Subtitle size: {int(round(float(self.mpv.sub_scale) * 100))}%")

    def set_subtitle_color(self, hex_color: str) -> None:
        self.mpv.sub_ass_override = "force"
        self.mpv.sub_color = hex_color
        self.osd_message.emit("Subtitle color updated")

    def set_subtitle_position(self, pos: int) -> None:
        self.mpv.sub_ass_override = "force"
        self.mpv.sub_pos = max(10, min(140, int(pos)))

    def reset_subtitle_style(self) -> None:
        self.mpv.sub_ass_override = "yes"
        self.mpv.sub_scale = 1.0
        self.mpv.sub_color = "#FFFFFF"
        self.mpv.sub_pos = 100
        self.mpv.sub_delay = 0.0
        self.osd_message.emit("Subtitle style reset")

    def set_subtitle_encoding(self, codepage: str) -> None:
        self.mpv.sub_codepage = codepage
        if self.current_subtitle_id() is not None:
            try:
                self.mpv.command("sub-reload")
            except Exception:
                pass
        self.osd_message.emit(f"Subtitle encoding: {codepage}")

    # ── Audio ────────────────────────────────────────────────────────

    def get_audio_tracks(self) -> list[MediaTrack]:
        return parse_mpv_tracks(getattr(self.mpv, "track_list", None), "audio")

    def current_audio_id(self) -> int | None:
        aid = getattr(self.mpv, "aid", None)
        return int(aid) if isinstance(aid, int) and not isinstance(aid, bool) else None

    def set_audio_track(self, track_id: int | None) -> None:
        self.mpv.aid = track_id if track_id is not None else "no"
        self.tracks_changed.emit()
        if track_id is None:
            self.osd_message.emit("Audio: Disabled")
        else:
            label = next((t.display_label for t in self.get_audio_tracks() if t.track_id == track_id), f"Track {track_id}")
            self.osd_message.emit(f"Audio: {label}")

    def cycle_audio(self, step: int = 1) -> None:
        nxt = cycle_track_id(self.get_audio_tracks(), self.current_audio_id(), step=step)
        self.set_audio_track(nxt)

    def load_external_audio(self, path: str) -> None:
        if not self.current_file:
            return
        try:
            self.mpv.command("audio-add", path, "select")
            self.tracks_changed.emit()
            self.osd_message.emit(f"Loaded audio: {Path(path).name}")
        except Exception as exc:
            self.error_occurred.emit(f"Failed to load audio: {exc}")

    def adjust_audio_delay(self, delta_sec: float) -> None:
        cur = float(getattr(self.mpv, "audio_delay", 0.0) or 0.0)
        new_val = round(cur + delta_sec, 2)
        self.mpv.audio_delay = new_val
        self.osd_message.emit(f"Audio delay: {new_val:+.2f}s")

    def get_audio_devices(self) -> list[tuple[str, str]]:
        raw = getattr(self.mpv, "audio_device_list", None) or []
        return [(str(d.get("name", "auto")), str(d.get("description", d.get("name", "Auto")))) for d in raw]

    def set_audio_device(self, device_name: str) -> None:
        self.mpv.audio_device = device_name
        self.osd_message.emit("Audio device updated")

    # ── Video & Extras ───────────────────────────────────────────────

    def set_aspect_ratio(self, ratio: str) -> None:
        self.mpv.video_aspect_override = ratio
        self.osd_message.emit("Aspect: Auto" if ratio == "-1" else f"Aspect: {ratio}")

    def set_crop(self, crop: str) -> None:
        self.mpv.video_crop = crop
        self.osd_message.emit("Crop: None" if not crop else f"Crop: {crop}")

    def rotate_video(self) -> None:
        cur = int(getattr(self.mpv, "video_rotate", 0) or 0)
        nxt = (cur + 90) % 360
        self.mpv.video_rotate = nxt
        self.osd_message.emit(f"Rotation: {nxt}°")

    def toggle_deinterlace(self) -> bool:
        nxt = not bool(getattr(self.mpv, "deinterlace", False))
        self.mpv.deinterlace = nxt
        self.osd_message.emit("Deinterlace: ON" if nxt else "Deinterlace: OFF")
        return nxt

    def toggle_hwdec(self) -> bool:
        cur = str(getattr(self.mpv, "hwdec", "auto-safe") or "no")
        enabled = cur == "no"
        self.mpv.hwdec = "auto-safe" if enabled else "no"
        self.osd_message.emit("Hardware accel: Auto" if enabled else "Hardware accel: OFF")
        return enabled

    def capture_screenshot(self, output_dir: Path | None = None) -> Path | None:
        if not self.current_file:
            return None
        target_dir = output_dir or (Path.home() / "Pictures" / "NOVA")
        target_dir.mkdir(parents=True, exist_ok=True)
        stem = Path(self.current_file).stem
        pos = int(float(getattr(self.mpv, "time_pos", 0.0) or 0.0))
        out_path = target_dir / f"{stem}_{pos}s.png"
        try:
            self.mpv.command("screenshot-to-file", str(out_path), "subtitles")
            self.osd_message.emit(f"Screenshot saved: {out_path.name}")
            return out_path
        except Exception as exc:
            self.error_occurred.emit(f"Screenshot failed: {exc}")
            return None

    def get_media_info(self) -> dict[str, str]:
        if not self.current_file:
            return {}
        w = getattr(self.mpv, "width", None) or "?"
        h = getattr(self.mpv, "height", None) or "?"
        fps = getattr(self.mpv, "container_fps", None)
        fps_str = f"{float(fps):.3f} fps" if fps else "—"
        v_codec = getattr(self.mpv, "video_codec", None) or "—"
        a_codec = getattr(self.mpv, "audio_codec_name", None) or "—"
        fmt = getattr(self.mpv, "file_format", None) or "—"
        hw = getattr(self.mpv, "hwdec_current", None) or getattr(self.mpv, "hwdec", "—")
        return {
            "File": Path(self.current_file).name,
            "Format": str(fmt),
            "Resolution": f"{w} × {h}",
            "Frame Rate": fps_str,
            "Video Codec": str(v_codec),
            "Audio Codec": str(a_codec),
            "HW Decode": str(hw),
            "Audio Tracks": str(len(self.get_audio_tracks())),
            "Subtitle Tracks": str(len(self.get_subtitle_tracks())),
        }

    def get_position_and_duration(self) -> tuple[float, float]:
        pos = float(getattr(self.mpv, "time_pos", 0.0) or 0.0)
        dur = float(getattr(self.mpv, "duration", 0.0) or 0.0)
        return pos, dur

    def shutdown(self) -> None:
        try:
            self.mpv.terminate()
        except Exception:
            pass
