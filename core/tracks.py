"""Track data models and mpv track parsing/cycling helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


_LANG_NAMES = {
    "eng": "English",
    "en": "English",
    "hin": "Hindi",
    "hi": "Hindi",
    "jpn": "Japanese",
    "ja": "Japanese",
    "spa": "Spanish",
    "es": "Spanish",
    "fre": "French",
    "fra": "French",
    "fr": "French",
    "ger": "German",
    "deu": "German",
    "de": "German",
    "kor": "Korean",
    "ko": "Korean",
    "chi": "Chinese",
    "zho": "Chinese",
    "zh": "Chinese",
    "ita": "Italian",
    "it": "Italian",
    "por": "Portuguese",
    "pt": "Portuguese",
    "rus": "Russian",
    "ru": "Russian",
    "ara": "Arabic",
    "ar": "Arabic",
}


@dataclass(frozen=True)
class MediaTrack:
    """Normalized representation of an mpv audio or subtitle track."""

    track_id: int
    kind: str  # 'audio' or 'sub'
    title: str
    lang: str
    codec: str
    external: bool
    selected: bool
    default: bool

    @property
    def display_label(self) -> str:
        """Return a clean human-readable track label for menus."""
        parts: list[str] = []
        lang_pretty = _LANG_NAMES.get(self.lang.lower(), self.lang.upper() if self.lang else "")
        if lang_pretty:
            parts.append(lang_pretty)
        if self.title and self.title.lower() != lang_pretty.lower():
            parts.append(self.title)
        if not parts:
            parts.append(f"Track {self.track_id}")
        label = " — ".join(parts)
        if self.external:
            label += " (External)"
        return label


def parse_mpv_tracks(raw_tracks: Iterable[dict] | None, kind: str) -> list[MediaTrack]:
    """Extract sorted MediaTrack objects of `kind` ('audio' or 'sub') using mpv's actual track IDs."""
    if not raw_tracks:
        return []
    result: list[MediaTrack] = []
    for item in raw_tracks:
        if item.get("type") != kind:
            continue
        tid = item.get("id")
        if tid is None:
            continue
        result.append(
            MediaTrack(
                track_id=int(tid),
                kind=kind,
                title=str(item.get("title") or "").strip(),
                lang=str(item.get("lang") or "").strip(),
                codec=str(item.get("codec") or "").strip(),
                external=bool(item.get("external", False)),
                selected=bool(item.get("selected", False)),
                default=bool(item.get("default", False)),
            )
        )
    result.sort(key=lambda t: t.track_id)
    return result


def cycle_track_id(
    tracks: list[MediaTrack],
    current_id: int | bool | None,
    step: int = 1,
) -> int | None:
    """Return the next/previous track_id, wrapping through None (Off) at the ends.

    Order: [None (Off), track_0.track_id, track_1.track_id, ...]
    """
    if not tracks:
        return None
    sequence: list[int | None] = [None] + [t.track_id for t in tracks]
    normalized_current: int | None = (
        int(current_id) if isinstance(current_id, int) and not isinstance(current_id, bool) else None
    )
    try:
        idx = sequence.index(normalized_current)
    except ValueError:
        idx = 0
    return sequence[(idx + step) % len(sequence)]
