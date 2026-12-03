"""Unit tests for time formatting and media file extension checks."""

import tempfile
import unittest
from pathlib import Path

from utils.time_format import format_timestamp, is_audio_file, is_subtitle_file, is_video_file


class TimeFormatTests(unittest.TestCase):
    def test_format_timestamp(self) -> None:
        self.assertEqual(format_timestamp(0), "00:00:00")
        self.assertEqual(format_timestamp(8070), "02:14:30")
        self.assertEqual(format_timestamp(-5), "00:00:00")
        self.assertEqual(format_timestamp(float("nan")), "00:00:00")
        self.assertEqual(format_timestamp(65, force_hours=False), "01:05")

    def test_extension_helpers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vid = Path(td) / "clip.MKV"
            vid.write_bytes(b"0")
            self.assertTrue(is_video_file(vid))
            self.assertFalse(is_video_file(Path(td) / "missing.mkv"))
        self.assertTrue(is_subtitle_file("subs.ass"))
        self.assertTrue(is_audio_file("dub.FLAC"))


if __name__ == "__main__":
    unittest.main()
