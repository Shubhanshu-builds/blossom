"""Qt OpenGL video surface backed by libmpv MpvRenderContext and ambient sampling."""

from __future__ import annotations

import numpy as np
from mpv import MpvGlGetProcAddressFn, MpvRenderContext
from PySide6.QtCore import QByteArray, QMetaObject, Qt, Signal
from PySide6.QtGui import QImage, QOpenGLContext
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from core.ambient import extract_ambient_color
from core.mpv_engine import NovaMpvEngine


class MpvVideoWidget(QOpenGLWidget):
    """Hardware-accelerated OpenGL widget rendering libmpv video frames."""

    ambient_sampled = Signal(tuple)  # (r, g, b)
    render_error = Signal(str)

    def __init__(self, engine: NovaMpvEngine, parent=None) -> None:
        super().__init__(parent)
        self.engine = engine
        self._render_ctx: MpvRenderContext | None = None
        self._proc_addr_fn = None
        self.setMouseTracking(True)

    def initializeGL(self) -> None:
        self.makeCurrent()

        def get_proc_address(_ctx, name):
            gl_ctx = QOpenGLContext.currentContext()
            if gl_ctx is None:
                return 0
            proc_name = name if isinstance(name, bytes) else str(name).encode("utf-8")
            addr = gl_ctx.getProcAddress(QByteArray(proc_name))
            return int(addr) if addr else 0

        # Keep reference alive for the lifetime of MpvRenderContext
        self._proc_addr_fn = MpvGlGetProcAddressFn(get_proc_address)
        try:
            self._render_ctx = MpvRenderContext(
                self.engine.mpv,
                "opengl",
                opengl_init_params={"get_proc_address": self._proc_addr_fn},
            )
            self._render_ctx.update_cb = self._on_mpv_update
        except Exception as exc:
            self.render_error.emit(f"OpenGL render initialization failed: {exc}")

    def _on_mpv_update(self) -> None:
        QMetaObject.invokeMethod(
            self,
            "update",
            Qt.ConnectionType.QueuedConnection,
        )

    def paintGL(self) -> None:
        if not self._render_ctx:
            return
        ratio = self.devicePixelRatio()
        width = max(1, int(self.width() * ratio))
        height = max(1, int(self.height() * ratio))
        fbo_id = self.defaultFramebufferObject()
        try:
            self._render_ctx.render(
                opengl_fbo={"fbo": fbo_id, "w": width, "h": height},
                flip_y=True,
            )
        except Exception:
            pass

    def sample_ambient(self) -> None:
        """Grab a downscaled 16x9 sample of the active frame and emit ambient RGB."""
        if not self._render_ctx or not self.engine.current_file or self.width() < 16 or self.height() < 9:
            return
        try:
            frame = self.grabFramebuffer()
            if frame.isNull():
                return
            tiny = frame.scaled(
                16,
                9,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation,
            ).convertToFormat(QImage.Format.Format_RGBA8888)
            ptr = tiny.constBits()
            arr = np.frombuffer(ptr, dtype=np.uint8).reshape((tiny.height(), tiny.width(), 4))
            rgb = extract_ambient_color(arr)
            self.ambient_sampled.emit(rgb)
        except Exception:
            pass

    def cleanup(self) -> None:
        if self._render_ctx is not None:
            self._render_ctx.update_cb = None
            try:
                self.makeCurrent()
                self._render_ctx.free()
                self.doneCurrent()
            except Exception:
                pass
            self._render_ctx = None
