"""Seekbar hover thumbnail preview generator with in-memory LRU caching.

Uses FFmpeg if available on PATH, otherwise falls back cleanly to an offscreen
libmpv OpenGL worker (or timestamp-only hover if offscreen GL is unavailable).
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from collections import OrderedDict

import mpv
from PySide6.QtCore import QByteArray, QObject, QThread, Signal, Slot
from PySide6.QtGui import QImage, QOffscreenSurface, QOpenGLContext
from PySide6.QtOpenGL import QOpenGLFramebufferObject


THUMB_W = 168
THUMB_H = 95


class _ThumbnailWorker(QObject):
    """Runs inside a dedicated worker QThread to extract thumbnails without blocking UI."""

    thumbnail_ready = Signal(str, int, QImage)  # (file_path, bucket_sec, image)

    def __init__(self, surface: QOffscreenSurface, gl_ctx: QOpenGLContext | None) -> None:
        super().__init__()
        self._surface = surface
        self._gl_ctx = gl_ctx
        self._ffmpeg = shutil.which("ffmpeg")
        self._mpv: mpv.MPV | None = None
        self._render_ctx: mpv.MpvRenderContext | None = None
        self._fbo: QOpenGLFramebufferObject | None = None
        self._proc_addr_fn = None
        self._loaded_file: str | None = None
        self._frame_event = threading.Event()
        self._lock = threading.Lock()
        self._pending: tuple[str, int] | None = None
        self._closing = False

    @Slot(str, int)
    def request_frame(self, file_path: str, bucket_sec: int) -> None:
        with self._lock:
            self._pending = (file_path, bucket_sec)
        self._process_latest()

    def _process_latest(self) -> None:
        while not self._closing:
            with self._lock:
                item = self._pending
                self._pending = None
            if item is None:
                return
            file_path, bucket_sec = item
            img = self._extract_ffmpeg(file_path, bucket_sec) if self._ffmpeg else self._extract_mpv(file_path, bucket_sec)
            if img is not None and not img.isNull() and not self._closing:
                self.thumbnail_ready.emit(file_path, bucket_sec, img)

    def _extract_ffmpeg(self, file_path: str, sec: int) -> QImage | None:
        try:
            cmd = [
                self._ffmpeg,
                "-ss", str(max(0, sec)),
                "-i", file_path,
                "-frames:v", "1",
                "-vf", f"scale={THUMB_W}:{THUMB_H}:force_original_aspect_ratio=decrease",
                "-f", "image2pipe",
                "-vcodec", "png",
                "-loglevel", "error",
                "-",
            ]
            proc = subprocess.run(cmd, capture_output=True, timeout=2.5)
            if proc.returncode == 0 and proc.stdout:
                img = QImage.fromData(proc.stdout, "PNG")
                return img if not img.isNull() else None
        except Exception:
            pass
        return None

    def _ensure_mpv_gl(self) -> bool:
        if self._render_ctx is not None:
            return True
        if self._gl_ctx is None or not self._gl_ctx.isValid():
            return False
        try:
            if not self._gl_ctx.makeCurrent(self._surface):
                return False
            self._fbo = QOpenGLFramebufferObject(THUMB_W, THUMB_H)
            self._mpv = mpv.MPV(
                vo="libmpv",
                ao="null",
                audio="no",
                sub="no",
                pause=True,
                hwdec="no",
                keep_open="yes",
                hr_seek="no",
            )

            def get_proc(_ctx, name):
                ctx = QOpenGLContext.currentContext()
                if not ctx:
                    return 0
                proc_name = name if isinstance(name, bytes) else str(name).encode("utf-8")
                addr = ctx.getProcAddress(QByteArray(proc_name))
                return int(addr) if addr else 0

            self._proc_addr_fn = mpv.MpvGlGetProcAddressFn(get_proc)
            self._render_ctx = mpv.MpvRenderContext(
                self._mpv,
                "opengl",
                opengl_init_params={"get_proc_address": self._proc_addr_fn},
            )
            self._render_ctx.update_cb = self._frame_event.set
            return True
        except Exception:
            self._cleanup_mpv()
            return False

    def _extract_mpv(self, file_path: str, sec: int) -> QImage | None:
        if not self._ensure_mpv_gl() or self._mpv is None or self._render_ctx is None or self._fbo is None:
            return None
        try:
            if self._loaded_file != file_path:
                self._frame_event.clear()
                self._mpv.pause = True
                self._mpv.play(file_path)
                self._loaded_file = file_path
                self._frame_event.wait(timeout=1.0)

            self._frame_event.clear()
            self._mpv.command("seek", max(0, sec), "absolute+keyframes")
            # Wait briefly for decoded frame callback
            deadline = time.monotonic() + 0.45
            while time.monotonic() < deadline and not self._closing:
                if self._frame_event.wait(timeout=0.12):
                    break

            if self._gl_ctx and self._gl_ctx.makeCurrent(self._surface):
                self._fbo.bind()
                self._render_ctx.render(
                    opengl_fbo={"fbo": self._fbo.handle(), "w": THUMB_W, "h": THUMB_H},
                    flip_y=True,
                )
                self._fbo.release()
                img = self._fbo.toImage()
                self._gl_ctx.doneCurrent()
                return img if not img.isNull() else None
        except Exception:
            pass
        return None

    @Slot()
    def cleanup(self) -> None:
        self._closing = True
        self._cleanup_mpv()

    def _cleanup_mpv(self) -> None:
        try:
            if self._render_ctx is not None:
                self._render_ctx.update_cb = None
                if self._gl_ctx and self._gl_ctx.makeCurrent(self._surface):
                    self._render_ctx.free()
                    if self._fbo is not None:
                        self._fbo = None
                    self._gl_ctx.doneCurrent()
                self._render_ctx = None
        except Exception:
            pass
        try:
            if self._mpv is not None:
                self._mpv.terminate()
                self._mpv = None
        except Exception:
            pass


class ThumbnailCacheManager(QObject):
    """Coordinates seekbar thumbnail caching and background extraction."""

    thumbnail_updated = Signal(int, QImage)  # (bucket_sec, QImage)
    _request_signal = Signal(str, int)
    _cleanup_signal = Signal()

    def __init__(self, bucket_seconds: int = 2, max_items: int = 120, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.bucket_seconds = max(1, bucket_seconds)
        self.max_items = max_items
        self._current_file: str | None = None
        self._cache: OrderedDict[int, QImage] = OrderedDict()
        self._last_request_at = 0.0

        # Surface and context created on GUI thread before moving context to worker thread
        self._surface = QOffscreenSurface()
        self._surface.create()
        self._gl_ctx: QOpenGLContext | None = QOpenGLContext()
        if not self._gl_ctx.create():
            self._gl_ctx = None

        self._thread = QThread(self)
        if self._gl_ctx is not None:
            self._gl_ctx.moveToThread(self._thread)

        self._worker = _ThumbnailWorker(self._surface, self._gl_ctx)
        self._worker.moveToThread(self._thread)
        self._request_signal.connect(self._worker.request_frame)
        self._cleanup_signal.connect(self._worker.cleanup)
        self._worker.thumbnail_ready.connect(self._on_worker_ready)
        self._thread.start()

    def set_file(self, file_path: str | None) -> None:
        if file_path != self._current_file:
            self._current_file = file_path
            self._cache.clear()

    def bucket_for(self, seconds: float) -> int:
        s = max(0, int(seconds))
        return (s // self.bucket_seconds) * self.bucket_seconds

    def get_or_request(self, seconds: float) -> QImage | None:
        if not self._current_file:
            return None
        bucket = self.bucket_for(seconds)
        if bucket in self._cache:
            self._cache.move_to_end(bucket)
            return self._cache[bucket]
        now = time.monotonic()
        if now - self._last_request_at >= 0.08:
            self._last_request_at = now
            self._request_signal.emit(self._current_file, bucket)
        return None

    @Slot(str, int, QImage)
    def _on_worker_ready(self, file_path: str, bucket: int, img: QImage) -> None:
        if file_path != self._current_file:
            return
        self._cache[bucket] = img
        self._cache.move_to_end(bucket)
        while len(self._cache) > self.max_items:
            self._cache.popitem(last=False)
        self.thumbnail_updated.emit(bucket, img)

    def shutdown(self) -> None:
        self._cleanup_signal.emit()
        self._thread.quit()
        self._thread.wait(1500)
        self._surface.destroy()
