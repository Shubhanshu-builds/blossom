"""Ambient frame color extraction, readability clamping, and smooth easing."""

from __future__ import annotations

import colorsys
from dataclasses import dataclass

import numpy as np


DEFAULT_AMBIENT_RGB = (238, 179, 130)  # Warm peach fallback matching NOVA aesthetic


@dataclass(frozen=True)
class RGBColor:
    """Simple immutable 8-bit RGB color with conversion helpers."""

    r: int
    g: int
    b: int

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def as_hex(self) -> str:
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"

    def rgba_css(self, alpha: float) -> str:
        a = max(0.0, min(1.0, alpha))
        return f"rgba({self.r}, {self.g}, {self.b}, {a:.3f})"


def clamp_for_readability(
    rgb: tuple[int, int, int],
    *,
    min_lightness: float = 0.56,
    max_lightness: float = 0.78,
    min_saturation: float = 0.32,
    max_saturation: float = 0.76,
) -> tuple[int, int, int]:
    """Convert RGB -> HSL and clamp lightness/saturation so controls stay legible on any scene."""
    r, g, b = (max(0, min(255, int(c))) / 255.0 for c in rgb)
    h, l, s = colorsys.rgb_to_hls(r, g, b)

    # Near-grayscale frames get a subtle cool-neutral tint instead of muddy grey
    if s < 0.08:
        s = min_saturation * 0.65
    else:
        s = max(min_saturation, min(max_saturation, s))

    l = max(min_lightness, min(max_lightness, l))

    nr, ng, nb = colorsys.hls_to_rgb(h, l, s)
    return (int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255)))


def extract_ambient_color(frame_rgba: np.ndarray) -> tuple[int, int, int]:
    """Extract a balanced ambient color from a downscaled (H, W, 3|4) RGB/RGBA numpy array.

    Weights the lower 40% horizon/control region more heavily so the seeker bar
    blends naturally with the bottom edge of the frame.
    """
    if frame_rgba.size == 0 or frame_rgba.ndim != 3 or frame_rgba.shape[2] < 3:
        return DEFAULT_AMBIENT_RGB

    rgb = frame_rgba[:, :, :3].astype(np.float32)
    h, w, _ = rgb.shape

    # Weight bottom 40% higher (3.0x) because the controls sit over that region
    row_weights = np.ones((h, 1), dtype=np.float32)
    bottom_start = int(h * 0.60)
    row_weights[bottom_start:, 0] = 3.0

    # Downweight extreme pitch-black (<18) and blown-out white (>242) pixels
    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    pixel_weights = row_weights * (0.35 + (chroma / 255.0) * 1.4)
    mask = (lum > 14.0) & (lum < 245.0)
    if np.any(mask):
        pixel_weights = pixel_weights * mask.astype(np.float32)

    total_weight = float(pixel_weights.sum())
    if total_weight <= 1e-5:
        return DEFAULT_AMBIENT_RGB

    weighted_rgb = (rgb * pixel_weights[:, :, None]).sum(axis=(0, 1)) / total_weight
    raw_rgb = (int(weighted_rgb[0]), int(weighted_rgb[1]), int(weighted_rgb[2]))
    return clamp_for_readability(raw_rgb)


class AmbientColorTracker:
    """Smoothly eases the live UI accent color toward sampled target colors."""

    def __init__(self, initial: tuple[int, int, int] = DEFAULT_AMBIENT_RGB) -> None:
        self._current = [float(initial[0]), float(initial[1]), float(initial[2])]
        self._target = [float(initial[0]), float(initial[1]), float(initial[2])]

    @property
    def current(self) -> RGBColor:
        return RGBColor(
            int(round(self._current[0])),
            int(round(self._current[1])),
            int(round(self._current[2])),
        )

    def set_target(self, rgb: tuple[int, int, int]) -> None:
        self._target = [float(rgb[0]), float(rgb[1]), float(rgb[2])]

    def reset(self, rgb: tuple[int, int, int] = DEFAULT_AMBIENT_RGB) -> RGBColor:
        self._current = [float(rgb[0]), float(rgb[1]), float(rgb[2])]
        self._target = list(self._current)
        return self.current

    def step(self, dt_seconds: float, tau_seconds: float = 0.95) -> tuple[RGBColor, bool]:
        """Advance exponential smoothing by dt_seconds.

        Returns (current_color, changed) where changed is True if RGB integer output shifted.
        """
        before = self.current
        alpha = 1.0 - pow(2.718281828, -max(0.0, dt_seconds) / max(0.05, tau_seconds))
        for i in range(3):
            self._current[i] += (self._target[i] - self._current[i]) * alpha
        after = self.current
        return after, (after != before)
