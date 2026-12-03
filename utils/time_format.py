"""Time, file filter, and path formatting helpers for NOVA."""

from __future__ import annotations

import os
from pathlib import Path

VIDEO_EXTENSIONS = frozenset({
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
    ".m4v", ".mpg", ".mpeg", ".ts", ".m2ts", ".3gp", ".ogv", ".vob",
})

SUBTITLE_EXTENSIONS = frozenset({".srt", ".ass", ".ssa", ".sub", ".vtt"})

AUDIO_EXTENSIONS = frozenset({
    ".mp3", ".aac", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".ac3", ".dts", ".eac3",
})


def format_timestamp(seconds: float | None, *, force_hours: bool = True) -> str:
    """Format seconds into HH:MM:SS or MM:SS."""
    if seconds is None or seconds < 0 or seconds != seconds:  # NaN guard
        return "00:00:00" if force_hours else "00:00"
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if force_hours or hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def is_video_file(path: str | Path) -> bool:
    """Return True if path has a supported video extension and exists as a file."""
    p = Path(path)
    return p.suffix.lower() in VIDEO_EXTENSIONS and p.is_file()


def is_subtitle_file(path: str | Path) -> bool:
    """Return True if path has a supported subtitle extension."""
    return Path(path).suffix.lower() in SUBTITLE_EXTENSIONS


def is_audio_file(path: str | Path) -> bool:
    """Return True if path has a supported external audio extension."""
    return Path(path).suffix.lower() in AUDIO_EXTENSIONS


def normalize_media_path(path: str | Path) -> str:
    """Return a normalized absolute path string for consistent DB keying."""
    return os.path.normcase(os.path.abspath(str(path)))


def app_data_dir() -> Path:
    """Return the per-user application data directory for NOVA."""
    base = os.environ.get("APPDATA") or str(Path.home())
    target = Path(base) / "NOVA"
    target.mkdir(parents=True, exist_ok=True)
    return target
