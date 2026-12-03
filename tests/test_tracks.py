"""Unit tests for mpv track parsing and ID-preserving cycling."""

import unittest

from core.tracks import cycle_track_id, parse_mpv_tracks


class TrackTests(unittest.TestCase):
    def test_parse_preserves_actual_mpv_track_ids(self) -> None:
        raw = [
            {"id": 1, "type": "video", "codec": "h264"},
            {"id": 4, "type": "sub", "lang": "jpn", "title": "Dialogue"},
            {"id": 2, "type": "sub", "lang": "eng", "title": "English (SDH)", "selected": True},
            {"id": 7, "type": "audio", "lang": "hin", "external": True},
        ]
        subs = parse_mpv_tracks(raw, "sub")
        self.assertEqual([t.track_id for t in subs], [2, 4])
        self.assertIn("English", subs[0].display_label)
        self.assertIn("Japanese", subs[1].display_label)

        audio = parse_mpv_tracks(raw, "audio")
        self.assertEqual(len(audio), 1)
        self.assertEqual(audio[0].track_id, 7)
        self.assertTrue(audio[0].display_label.endswith("(External)"))

    def test_cycle_track_id_wraps_through_off(self) -> None:
        raw = [
            {"id": 3, "type": "sub", "lang": "eng"},
            {"id": 8, "type": "sub", "lang": "hin"},
        ]
        tracks = parse_mpv_tracks(raw, "sub")
        self.assertEqual(cycle_track_id(tracks, None, step=1), 3)
        self.assertEqual(cycle_track_id(tracks, 3, step=1), 8)
        self.assertIsNone(cycle_track_id(tracks, 8, step=1))
        self.assertEqual(cycle_track_id(tracks, None, step=-1), 8)


if __name__ == "__main__":
    unittest.main()
