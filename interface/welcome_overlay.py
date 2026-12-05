"""Idle welcome drop-zone and recent single-file history overlay."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.storage import RecentEntry
from utils.time_format import format_timestamp


class WelcomeOverlay(QWidget):
    """Minimal frosted start screen shown when no video is loaded."""

    open_file_clicked = Signal()
    recent_file_clicked = Signal(str)
    clear_recent_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background-color: rgba(9, 11, 16, 240);")

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(self)
        card.setFixedWidth(440)
        card.setStyleSheet(
            """
            QFrame {
                background-color: rgba(255, 255, 255, 10);
                border: 1px solid rgba(255, 255, 255, 24);
                border-radius: 18px;
            }
            """
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 28, 28, 24)
        layout.setSpacing(12)

        title = QLabel("NOVA", card)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "color: #F4F6FA; font-size: 28px; font-weight: 700; letter-spacing: 5px; border: none; background: transparent;"
        )

        subtitle = QLabel("Drop a video file anywhere to play", card)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(
            "color: rgba(230, 235, 245, 155); font-size: 13px; border: none; background: transparent;"
        )

        open_btn = QPushButton("Open Video File", card)
        open_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(238, 179, 130, 48);
                color: #FFF7F0;
                border: 1px solid rgba(238, 179, 130, 140);
                border-radius: 10px;
                padding: 10px 18px;
                font-size: 13.5px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: rgba(238, 179, 130, 78);
            }
            """
        )
        open_btn.clicked.connect(self.open_file_clicked)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(4)
        layout.addWidget(open_btn)

        # Recent files container
        self._recent_header = QWidget(card)
        self._recent_header.setStyleSheet("border: none; background: transparent;")
        rh_layout = QHBoxLayout(self._recent_header)
        rh_layout.setContentsMargins(2, 8, 2, 0)
        rh_lbl = QLabel("RECENTLY OPENED")
        rh_lbl.setStyleSheet(
            "color: rgba(255, 255, 255, 115); font-size: 10.5px; font-weight: 600; letter-spacing: 0.8px;"
        )
        clear_btn = QPushButton("Clear")
        clear_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.setStyleSheet(
            "QPushButton { color: rgba(255,255,255,130); background: transparent; border: none; font-size: 11px; }"
            "QPushButton:hover { color: #FFFFFF; }"
        )
        clear_btn.clicked.connect(self.clear_recent_clicked)
        rh_layout.addWidget(rh_lbl)
        rh_layout.addStretch(1)
        rh_layout.addWidget(clear_btn)

        self._recent_list = QVBoxLayout()
        self._recent_list.setSpacing(4)

        layout.addWidget(self._recent_header)
        layout.addLayout(self._recent_list)
        outer.addWidget(card)

    def set_recent_files(self, entries: list[RecentEntry]) -> None:
        while self._recent_list.count():
            item = self._recent_list.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        has_entries = bool(entries)
        self._recent_header.setVisible(has_entries)
        for entry in entries[:5]:
            pos_str = format_timestamp(entry.position_sec)
            btn = QPushButton(f"{entry.title}   •   {pos_str}")
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(entry.path)
            btn.setStyleSheet(
                """
                QPushButton {
                    text-align: left;
                    color: rgba(236, 240, 246, 210);
                    background-color: rgba(255, 255, 255, 10);
                    border: 1px solid rgba(255, 255, 255, 14);
                    border-radius: 8px;
                    padding: 7px 11px;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background-color: rgba(255, 255, 255, 26);
                }
                """
            )
            btn.clicked.connect(lambda _=False, p=entry.path: self.recent_file_clicked.emit(p))
            self._recent_list.addWidget(btn)
