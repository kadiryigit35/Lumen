import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pysrt

from app import lyrics
from app.subtrans import stt


def segment(index, start, end, **overrides):
    fields = dict(id=index, start=start, end=end, text="örnek",
                  words=[SimpleNamespace(start=start, end=end, word=" örnek")],
                  avg_logprob=-0.3, compression_ratio=1.2)
    fields.update(overrides)
    return SimpleNamespace(**fields)


class LyricsRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.first = [segment(1, 0, 27.44), segment(2, 57, 60)]
        self.info = SimpleNamespace(duration=60, language="tr")
        self.model = Mock()

    def recover(self, candidates):
        self.model.transcribe.return_value = iter(candidates), self.info
        return stt._recover_lyrics(self.model, "test.wav", self.first, self.info,
                                   {"word_timestamps": True}, Mock())

    def test_retry_only_missing_time_in_absolute_coordinates(self):
        extra = [segment(1, 28, 34), segment(2, 40, 42), segment(3, 50, 57)]
        result = self.recover(extra)
        self.assertEqual(result, [self.first[0], *extra, self.first[1]])
        self.model.transcribe.assert_called_once_with(
            "test.wav", language="tr", word_timestamps=True, temperature=0.0,
            no_repeat_ngram_size=6, clip_timestamps=[27.44, 37.44, 37.44, 47.44, 47.44, 57])

    def test_short_pause_does_not_trigger_retry(self):
        self.first[1].start = 31
        self.assertEqual(self.recover([]), self.first)
        self.model.transcribe.assert_not_called()

    def test_reject_unreliable_repeats_and_overlaps(self):
        words = [SimpleNamespace(start=45, end=45)] * 4
        candidates = [segment(1, 26, 28), segment(2, 29, 30, avg_logprob=-1.5),
                      segment(3, 31, 36, compression_ratio=9), segment(4, 42, 45, words=words),
                      segment(5, 55, 58)]
        self.assertEqual(self.recover(candidates), self.first)

    def test_failed_retry_preserves_first_pass(self):
        self.model.transcribe.side_effect = RuntimeError("test")
        with patch("builtins.print"):
            self.assertEqual(self.recover([]), self.first)

    def test_leading_and_trailing_gaps(self):
        self.assertEqual(stt._lyrics_clips([segment(1, 10, 19)], 31), [0, 10, 19, 29, 29, 31])

    def test_selected_audio_track_is_passed_to_ffmpeg(self):
        window = Mock(source="test.mkv", kind="video", _lyrics_dlg=None)
        window.backend.tracks.return_value = [{"selected": False, "ff_index": 1},
                                               {"selected": True, "ff_index": 2}]
        with patch.object(lyrics, "installed_model", return_value="small"), \
                patch.object(lyrics, "LyricsDialog") as dialog, patch.object(stt, "media_tool", return_value="ffmpeg"):
            lyrics.open_lyrics(window)
            dialog.assert_called_once_with(window, "test.mkv", "small", ff_index=2)
            cmd = stt.build_audio_cmd(window.source, "out.wav", ff_index=2)
            self.assertEqual(cmd[cmd.index("-map") + 1], "0:2")


class LyricsFormattingTests(unittest.TestCase):
    def test_partial_alignment_preserves_full_text(self):
        seg = dict(start=1, end=4, text="bir iki üç", words=[[1, 2, "bir"], [3, 4, "üç"]])
        for size in range(4):
            self.assertIn("bir iki üç", lyrics.to_srt([seg], size))

    def test_group_sizes_and_zero_length_words(self):
        seg = dict(start=1, end=3, text="bir iki üç dört",
                   words=[[1, 1.5, "bir"], [1.5, 3, "iki"], [3, 3, "üç"], [3, 3, "dört"]])
        for size, count in [(0, 1), (1, 4), (2, 2), (3, 2)]:
            cues = pysrt.from_string(lyrics.to_srt([seg], size))
            self.assertEqual(len(cues), count)
            self.assertEqual(" ".join(c.text for c in cues), seg["text"])
            self.assertTrue(all(c.start < c.end for c in cues))
            self.assertTrue(all(a.end <= b.start for a, b in zip(cues, cues[1:])))
            self.assertEqual(cues[-1].end.ordinal, 3000)
