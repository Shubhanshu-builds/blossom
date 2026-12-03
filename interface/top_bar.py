"""Minimal top overlay bar with filename, Open button, PiP, and window controls."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from interface.icons import make_icon


class TopOverlayBar(QWidget):
    """Frameless top overlay header with drag-to-move window support."""

    open_clicked = Signal()
    pip_clicked = Signal()
    minimize_clicked = Signal()
    maximize_clicked = Signal()
    close_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(54)
        self.setMouseTracking(True)
        self._drag_origin = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 14, 10)
        layout.setSpacing(10)

        self._file_icon = QLabel(self)
        self._file_icon.setPixmap(make_icon("file", "#E8ECF2", 20).pixmap(20, 20))
        self._file_icon.setFixedSize(22, 22)

        self._title_label = QLabel("NOVA", self)
        self._title_label.setStyleSheet(
            "color: rgba(242, 245, 250, 0.92); font-size: 14px; font-weight: 500; background: transparent;"
        )

        self._open_btn = QPushButton(" Open", self)
        self._open_btn.setIcon(make_icon("open", "#E8ECF2", 16))
        self._open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(255, 255, 255, 0.10);
                color: rgba(242, 245, 250, 0.92);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 13px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.20);
            }
            """
        )
        self._open_btn.clicked.connect(self.open_clicked)

        layout.addWidget(self._file_icon)
        layout.addWidget(self._title_label)
        layout.addSpacing(6)
        layout.addWidget(self._open_btn)
        layout.addStretch(1)

        self._pip_btn = self._make_win_btn("pip", "Picture-in-Picture / Always on Top (Ctrl+P)")
        self._min_btn = self._make_win_btn("minimize", "Minimize")
        self._max_btn = self._make_win_btn("maximize", "Maximize / Restore")
        self._close_btn = self._make_win_btn("close", "Close", danger=True)

        self._pip_btn.clicked.connect(self.pip_clicked)
        self._min_btn.clicked.connect(self.minimize_clicked)
        self._max_btn.clicked.connect(self.maximize_clicked)
        self._close_btn.clicked.connect(self.close_clicked)

        for btn in (self._pip_btn, self._min_btn, self._max_btn, self._close_btn):
            layout.addWidget(btn)

    def _make_win_btn(self, icon_name: str, tooltip: str, *, danger: bool = False) -> QPushButton:
        btn = QPushButton(self)
        btn.setIcon(make_icon(icon_name, "#E8ECF2", 16))
        btn.setToolTip(tooltip)
        btn.setFixedSize(32, 28)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        hover_bg = "rgba(220, 68, 68, 0.78)" if danger else "rgba(255, 255, 255, 0.14)"
        btn.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                border: none;
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
            }}
            """
        )
        return btn

    def set_title(self, title: str | None) -> None:
        self._title_label.setText(title if title else "NOVA")

    def set_pip_active(self, active: bool) -> None:
        color = "#FFFFFF" if active else "#E8ECF2"
        self._pip_btn.setIcon(make_icon("pip", color, 16))
        bg = "rgba(255, 255, 255, 0.22)" if active else "transparent"
        self._pip_btn.setStyleSheet(
            f"QPushButton {{ background: {bg}; border: none; border-radius: 6px; }}"
            "QPushButton:hover { background-color: rgba(255, 255, 255, 0.18); }"
        )

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor(8, 10, 14, 190))
        grad.setColorAt(1.0, QColor(8, 10, 14, 0))
        p.fillRect(self.rect(), grad)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            if win and not win.isFullScreen():
                handle = win.windowHandle()
                if handle and handle.startSystemMove():
                    return
                self._drag_origin = event.globalPosition().toPoint() - win.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            win = self.window()
            if win and not win.isFullScreen():
                win.move(event.globalPosition().toPoint() - self._drag_origin)

    def mouseReleaseEvent(self, _event) -> None:
        self._drag_origin = None

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximize_clicked.emit()
