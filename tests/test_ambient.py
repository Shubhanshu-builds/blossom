"""Unit tests for ambient frame color extraction, clamping, and easing."""

import colorsys
import unittest

import numpy as np

from core.ambient import (
    DEFAULT_AMBIENT_RGB,
    AmbientColorTracker,
    clamp_for_readability,
    extract_ambient_color,
)


class AmbientTests(unittest.TestCase):
    def test_clamp_prevents_invisible_dark_and_washed_out_bright(self) -> None:
        dark = clamp_for_readability((2, 2, 3))
        _, l_dark, _ = colorsys.rgb_to_hls(*(c / 255.0 for c in dark))
        self.assertGreaterEqual(l_dark, 0.55)

        bright = clamp_for_readability((255, 255, 255))
        _, l_bright, _ = colorsys.rgb_to_hls(*(c / 255.0 for c in bright))
        self.assertLessEqual(l_bright, 0.79)

    def test_extract_weights_bottom_horizon_higher(self) -> None:
        # Top rows deep blue, bottom rows warm orange/peach
        frame = np.zeros((9, 16, 4), dtype=np.uint8)
        frame[:5, :, :3] = (20, 40, 180)
        frame[5:, :, :3] = (235, 145, 70)
        frame[:, :, 3] = 255

        r, g, b = extract_ambient_color(frame)
        self.assertGreater(r, b)

    def test_empty_frame_falls_back(self) -> None:
        empty = np.zeros((0, 0, 4), dtype=np.uint8)
        self.assertEqual(extract_ambient_color(empty), DEFAULT_AMBIENT_RGB)

    def test_tracker_interpolates_gradually(self) -> None:
        tracker = AmbientColorTracker((200, 120, 80))
        tracker.set_target((80, 180, 220))
        mid, changed = tracker.step(0.1, tau_seconds=1.0)
        self.assertTrue(changed)
        self.assertGreater(mid.r, 80)
        self.assertLess(mid.r, 200)


if __name__ == "__main__":
    unittest.main()
