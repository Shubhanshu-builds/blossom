"""Shortcut mapping tests (runs in CI where PySide6 is installed)."""

import importlib.util
import unittest


HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed locally")
class ShortcutTests(unittest.TestCase):
    def test_playback_navigation_keys(self) -> None:
        from PySide6.QtCore import Qt
        from utils.shortcuts import resolve_key_action

        none = Qt.KeyboardModifier.NoModifier
        shift = Qt.KeyboardModifier.ShiftModifier

        self.assertEqual(resolve_key_action(Qt.Key.Key_Space, none), "toggle_play")
        self.assertEqual(resolve_key_action(Qt.Key.Key_Up, none), "volume_up")
        self.assertEqual(resolve_key_action(Qt.Key.Key_Down, none), "volume_down")
        self.assertEqual(resolve_key_action(Qt.Key.Key_Left, none), "seek_back_10")
        self.assertEqual(resolve_key_action(Qt.Key.Key_Right, none), "seek_fwd_10")
        self.assertEqual(resolve_key_action(Qt.Key.Key_Left, shift), "seek_back_5")
        self.assertEqual(resolve_key_action(Qt.Key.Key_Right, shift), "seek_fwd_5")


if __name__ == "__main__":
    unittest.main()
