"""Keyboard shortcut registry and key-event mapping for NOVA."""

from __future__ import annotations

from dataclasses import dataclass
from PySide6.QtCore import Qt


@dataclass(frozen=True)
class ShortcutSpec:
    keys: str
    description: str


SHORTCUTS: list[ShortcutSpec] = [
    ShortcutSpec("Space", "Play / Pause"),
    ShortcutSpec("S", "Stop playback"),
    ShortcutSpec("Left / Right", "Seek backward / forward 10s"),
    ShortcutSpec("Shift + Left / Right", "Seek backward / forward 5s"),
    ShortcutSpec("Up / Down", "Volume up / down 5%"),
    ShortcutSpec("M", "Toggle mute"),
    ShortcutSpec("F / Double-Click", "Toggle fullscreen"),
    ShortcutSpec("Esc", "Exit fullscreen / close menu"),
    ShortcutSpec("[ / ]", "Decrease / Increase speed"),
    ShortcutSpec("Backspace", "Reset speed to 1.0x"),
    ShortcutSpec(". / ,", "Frame step forward / backward"),
    ShortcutSpec("L", "Cycle A-B repeat (Set A -> Set B -> Clear)"),
    ShortcutSpec("V / Shift+V", "Next / Previous subtitle track"),
    ShortcutSpec("G / H", "Increase / Decrease subtitle delay"),
    ShortcutSpec("B / Shift+B", "Next / Previous audio track"),
    ShortcutSpec("J / K", "Decrease / Increase audio delay"),
    ShortcutSpec("Ctrl+O", "Open file"),
    ShortcutSpec("Shift+S", "Capture screenshot"),
    ShortcutSpec("I", "Media information"),
    ShortcutSpec("Ctrl+P", "Toggle always-on-top mini mode"),
]


def resolve_key_action(key: int, modifiers: Qt.KeyboardModifier) -> str | None:
    """Map a Qt key + modifiers to a logical NOVA action name."""
    shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
    ctrl = bool(modifiers & Qt.KeyboardModifier.ControlModifier)

    if ctrl:
        if key == Qt.Key.Key_O:
            return "open_file"
        if key == Qt.Key.Key_P:
            return "toggle_pip"
        if key == Qt.Key.Key_Left:
            return "seek_back_10"
        if key == Qt.Key.Key_Right:
            return "seek_fwd_10"
        return None

    mapping: dict[int, str] = {
        Qt.Key.Key_Space: "toggle_play",
        Qt.Key.Key_S: "screenshot" if shift else "stop",
        Qt.Key.Key_Left: "seek_back_5" if shift else "seek_back_10",
        Qt.Key.Key_Right: "seek_fwd_5" if shift else "seek_fwd_10",
        Qt.Key.Key_Up: "volume_up",
        Qt.Key.Key_Down: "volume_down",
        Qt.Key.Key_M: "toggle_mute",
        Qt.Key.Key_F: "toggle_fullscreen",
        Qt.Key.Key_Escape: "escape",
        Qt.Key.Key_BracketLeft: "speed_down",
        Qt.Key.Key_BracketRight: "speed_up",
        Qt.Key.Key_Backspace: "speed_reset",
        Qt.Key.Key_Period: "frame_forward",
        Qt.Key.Key_Comma: "frame_backward",
        Qt.Key.Key_L: "ab_repeat",
        Qt.Key.Key_V: "sub_prev" if shift else "sub_next",
        Qt.Key.Key_G: "sub_delay_up",
        Qt.Key.Key_H: "sub_delay_down",
        Qt.Key.Key_B: "audio_prev" if shift else "audio_next",
        Qt.Key.Key_J: "audio_delay_down",
        Qt.Key.Key_K: "audio_delay_up",
        Qt.Key.Key_I: "media_info",
    }
    return mapping.get(key)
