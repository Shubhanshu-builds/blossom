"""Programmatic crisp SVG icons for NOVA UI controls."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


_SVG_TEMPLATES: dict[str, str] = {
    "file": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="4" width="18" height="16" rx="3"/>
            <polygon points="10,9 16,12 10,15" fill="{color}" stroke="none"/>
        </svg>
    """,
    "play": """
        <svg viewBox="0 0 24 24" fill="{color}">
            <path d="M8.5 5.8c0-.9.98-1.45 1.75-.98l9.2 5.6c.73.44.73 1.52 0 1.96l-9.2 5.6c-.77.47-1.75-.08-1.75-.98V5.8z"/>
        </svg>
    """,
    "pause": """
        <svg viewBox="0 0 24 24" fill="{color}">
            <rect x="6.5" y="5" width="4" height="14" rx="1.4"/>
            <rect x="13.5" y="5" width="4" height="14" rx="1.4"/>
        </svg>
    """,
    "prev": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <line x1="6" y1="6" x2="6" y2="18"/>
            <polygon points="18,6 9.5,12 18,18" fill="{color}" stroke="none"/>
        </svg>
    """,
    "next": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
            <line x1="18" y1="6" x2="18" y2="18"/>
            <polygon points="6,6 14.5,12 6,18" fill="{color}" stroke="none"/>
        </svg>
    """,
    "back10": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 5a7 7 0 1 1-6.6 4.7"/>
            <polyline points="8.5,5.2 12,5 10.6,2"/>
            <text x="12" y="15.3" text-anchor="middle" font-size="7.2" font-family="Segoe UI, Arial" font-weight="600" fill="{color}" stroke="none">10</text>
        </svg>
    """,
    "fwd10": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 5a7 7 0 1 0 6.6 4.7"/>
            <polyline points="15.5,5.2 12,5 13.4,2"/>
            <text x="12" y="15.3" text-anchor="middle" font-size="7.2" font-family="Segoe UI, Arial" font-weight="600" fill="{color}" stroke="none">10</text>
        </svg>
    """,
    "volume": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="4,9 8.5,9 13.5,5 13.5,19 8.5,15 4,15" fill="none"/>
            <path d="M16.8 8.8a4.5 4.5 0 0 1 0 6.4"/>
            <path d="M19.3 6.3a8 8 0 0 1 0 11.4"/>
        </svg>
    """,
    "mute": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="4,9 8.5,9 13.5,5 13.5,19 8.5,15 4,15" fill="none"/>
            <line x1="17" y1="9" x2="21.5" y2="15"/>
            <line x1="21.5" y1="9" x2="17" y2="15"/>
        </svg>
    """,
    "cc": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2.5" y="5" width="19" height="14" rx="2.6"/>
            <path d="M10.2 10.2a2.2 2.2 0 1 0 0 3.6"/>
            <path d="M17.2 10.2a2.2 2.2 0 1 0 0 3.6"/>
        </svg>
    """,
    "settings": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="3"/>
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09c-.66 0-1.25.4-1.51 1z"/>
        </svg>
    """,
    "fullscreen": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="8,4 4,4 4,8"/>
            <polyline points="16,4 20,4 20,8"/>
            <polyline points="8,20 4,20 4,16"/>
            <polyline points="16,20 20,20 20,16"/>
        </svg>
    """,
    "unfullscreen": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="4,9 9,9 9,4"/>
            <polyline points="20,9 15,9 15,4"/>
            <polyline points="4,15 9,15 9,20"/>
            <polyline points="20,15 15,15 15,20"/>
        </svg>
    """,
    "pip": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3" y="4.5" width="18" height="15" rx="2.4"/>
            <rect x="11.5" y="11" width="7.5" height="6" rx="1.2" fill="{color}" fill-opacity="0.35"/>
        </svg>
    """,
    "minimize": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round">
            <line x1="6" y1="12" x2="18" y2="12"/>
        </svg>
    """,
    "maximize": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <rect x="6" y="6" width="12" height="12" rx="1.6"/>
        </svg>
    """,
    "close": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round">
            <line x1="6.5" y1="6.5" x2="17.5" y2="17.5"/>
            <line x1="17.5" y1="6.5" x2="6.5" y2="17.5"/>
        </svg>
    """,
    "open": """
        <svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3.5 7.5a2 2 0 0 1 2-2h4.2l2 2h6.8a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2v-9z"/>
        </svg>
    """,
}


def make_icon(name: str, color: str = "#ECEFF4", size: int = 24) -> QIcon:
    """Render an inline SVG template into a sharp HiDPI QIcon."""
    svg = _SVG_TEMPLATES.get(name, _SVG_TEMPLATES["file"]).format(color=color)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2.0)
    return QIcon(pixmap)
