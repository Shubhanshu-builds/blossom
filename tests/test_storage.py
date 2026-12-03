"""Unit tests for SQLite playback resume and recent files storage."""

import tempfile
import unittest
from pathlib import Path

from core.storage import NovaStorage


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.db = NovaStorage(self.tmp_path / "test_nova.db")
        self.video = self.tmp_path / "movie.mkv"
        self.video.write_bytes(b"fake")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_resume_threshold_logic(self) -> None:
        self.db.save_position(self.video, 3.0, 1000.0)
        self.assertIsNone(self.db.get_resume_position(self.video))

        self.db.save_position(self.video, 960.0, 1000.0)
        self.assertIsNone(self.db.get_resume_position(self.video))

        self.db.save_position(self.video, 420.5, 1000.0)
        self.assertAlmostEqual(self.db.get_resume_position(self.video) or 0.0, 420.5)

    def test_recent_files_filters_missing_and_clears(self) -> None:
        missing = self.tmp_path / "deleted.mp4"
        self.db.save_position(missing, 50.0, 200.0)
        self.db.save_position(self.video, 50.0, 200.0)

        recent = self.db.get_recent_files()
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0].title, "movie.mkv")

        self.db.clear_recent_files()
        self.assertEqual(self.db.get_recent_files(), [])

    def test_settings_roundtrip(self) -> None:
        self.assertEqual(self.db.get_setting("volume", "100"), "100")
        self.db.set_setting("volume", "82.5")
        self.assertEqual(self.db.get_setting("volume"), "82.5")


if __name__ == "__main__":
    unittest.main()
