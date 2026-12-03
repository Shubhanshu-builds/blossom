"""NOVA — Lightweight, offline-first Windows desktop video player."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _configure_dll_search_paths() -> None:
    """Ensure bundled libmpv DLLs are discoverable before importing python-mpv."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS))
        candidates.append(Path(sys.executable).resolve().parent)
    here = Path(__file__).resolve().parent
    candidates.extend([here, here / "vendor" / "mpv"])

    existing_path = os.environ.get("PATH", "")
    prepend: list[str] = []
    for folder in candidates:
        if folder.is_dir():
            s = str(folder)
            prepend.append(s)
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(s)
                except OSError:
                    pass
    if prepend:
        os.environ["PATH"] = os.pathsep.join(prepend) + os.pathsep + existing_path


_configure_dll_search_paths()

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QSurfaceFormat  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from interface.main_window import NovaMainWindow  # noqa: E402


def main() -> int:
    # Request a clean OpenGL surface compatible with libmpv render context
    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    QSurfaceFormat.setDefaultFormat(fmt)

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("NOVA")
    app.setOrganizationName("NOVA")

    initial_file = sys.argv[1] if len(sys.argv) > 1 else None
    window = NovaMainWindow(initial_file=initial_file)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
