"""Oynatma gerilemeleri. Gerçek bir YouTube adresi, mpv penceresi veya ağ bağlantısı gerekmez."""
import io
import unittest
from unittest.mock import Mock, patch

from app import media, streams, ytproxy
from app.backends.mpv_backend import MpvBackend, _load_options
from app.window import MainWindow, SEEK_TIMEOUT


WATCH = "https://www.youtube.com/watch?v=example&t=2s"


class BackendTests(unittest.TestCase):
    def test_online_cache_and_return_to_local_profile(self):
        for profile, forward, back in (("low", 32, 16), ("mid", 100, 50), ("high", 300, 100)):
            with self.subTest(profile=profile):
                options = {}
                backend = Mock(_default_ua="Lumen", _ua_set=False, _online=False)
                backend._apply_cache.side_effect = lambda: MpvBackend._apply_cache(backend)
                backend._set.side_effect = options.__setitem__
                backend._mpv.command.return_value = {}
                MpvBackend.apply_profile(backend, profile)
                MpvBackend.load(backend, "https://example.org/test.mp4")
                self.assertEqual(options["demuxer-max-bytes"], "512MiB")
                self.assertEqual(options["demuxer-max-back-bytes"], "192MiB")
                self.assertEqual(options["demuxer-readahead-secs"], 600)
                self.assertEqual(options["demuxer-seekable-cache"], "yes")
                self.assertEqual(options["stream-buffer-size"], "4MiB")
                MpvBackend.load(backend, "https://example.org/video", audio="https://example.org/audio")
                self.assertEqual(options["stream-buffer-size"], "128KiB")
                self.assertEqual(options["demuxer-max-bytes"], "512MiB")
                self.assertEqual(options["demuxer-max-back-bytes"], "192MiB")
                self.assertEqual(options["demuxer-readahead-secs"], 600)
                MpvBackend.load(backend, "local.mp4")
                self.assertEqual(options["demuxer-max-bytes"], f"{forward}MiB")
                self.assertEqual(options["demuxer-max-back-bytes"], f"{back}MiB")
                self.assertEqual(options["demuxer-readahead-secs"], 120)
                self.assertNotIn("cache-secs", options)

    def test_load_without_version_tuple(self):
        player = Mock(spec=["command"])
        player.command.return_value = {"playlist_entry_id": 17}
        backend = Mock(_mpv=player, _default_ua="Lumen", _ua_set=False)
        url = "https://example.org/video"
        audio = "https://example.org/audio?a=1,2"
        MpvBackend.load(backend, url, audio=audio, title="A, B", use_ytdl=False)
        player.command.assert_called_once_with("loadfile", url=url, flags="replace", options=_load_options({
            "audio-files": audio, "force-media-title": "A, B", "ytdl": "no", "pause": "no",
        }))
        self.assertEqual(backend._entry_id, 17)
        backend.error.emit.assert_not_called()

    def test_loadfile_keeps_commas_and_counts_utf8_bytes(self):
        title = "Günlük, #2, 🐈, pause=yes"
        audio = "https://example.org/audio?fmt=1,2"
        opts = _load_options({"force-media-title": title, "audio-files": audio, "pause": "no"})
        self.assertEqual(opts, f"force-media-title=%{len(title.encode())}%{title},"
                               f"audio-files=%{len(audio)}%{audio},pause=%2%no")

    def test_log_is_not_a_terminal_error_and_stale_end_is_ignored(self):
        backend = Mock(_entry_id=2, _last_err="")
        with patch("builtins.print"):
            MpvBackend._log(backend, "error", "ffmpeg", "HTTP error 403")
        MpvBackend._handle_entry_event(backend, 1, "error", "old")
        backend.error.emit.assert_not_called()
        MpvBackend._handle_entry_event(backend, 2, "error", backend._last_err)
        backend.error.emit.assert_called_once_with("[ffmpeg] HTTP error 403")
        backend._set_state.assert_called_once_with("idle")
        MpvBackend._handle_entry_event(backend, 2, "loaded", "")
        backend.loaded.emit.assert_not_called()


class StreamTests(unittest.TestCase):
    def test_split_formats_can_arrive_in_reverse_order(self):
        info = {"requested_formats": [
            {"url": "audio", "acodec": "opus", "vcodec": "none"},
            {"url": "video", "acodec": "none", "vcodec": "avc1"},
        ]}
        result = streams._to_resolved(info, WATCH)
        self.assertEqual((result.url, result.audio), ("video", "audio"))

    def test_audio_only_youtube_video_is_rejected_but_music_is_allowed(self):
        info = {"url": "audio", "vcodec": "none"}
        with self.assertRaises(RuntimeError):
            streams._to_resolved(info, WATCH)
        self.assertEqual(streams._to_resolved(info, WATCH.replace("www.", "music.")).url, "audio")

    def test_combined_retry_does_not_select_split_format_again(self):
        with patch.object(streams, "_get_ydl") as ydl:
            ydl.return_value.extract_info.side_effect = [ValueError("no format"), {"url": "combined"}]
            self.assertEqual(streams.extract(WATCH, streams.COMBINED_FORMAT).url, "combined")
            self.assertEqual([call.args[0] for call in ydl.call_args_list], [streams.COMBINED_FORMAT] * 2)


class ProxyTests(unittest.TestCase):
    def test_first_packet_forwarded_before_reading_more_and_range_is_bounded(self):
        handler = Mock(path="/test", headers={"Range": "bytes=10-14"}, wfile=io.BytesIO())
        entry = Mock(mime="video/mp4")
        entry.size.return_value = 100

        received = []
        class Upstream(io.BytesIO):
            def read1(self, size):
                received.append(handler.wfile.getvalue())
                return super().read1(min(size, 2))

        entry.open.return_value = Upstream(b"abcdefg")
        with patch.dict(ytproxy._REG, test=entry):
            ytproxy._Handler._serve(handler, head=False)
        entry.open.assert_called_once_with(10, 14)
        self.assertEqual(received, [b"", b"ab", b"abcd"])
        self.assertEqual(handler.wfile.getvalue(), b"abcde")


class SeekTests(unittest.TestCase):
    def setUp(self):
        p = self.player = Mock(source=WATCH, state="playing", duration=2400, _seeking=False,
                               _t={"load": 1, "file": 2, "frame": 3}, _seek_notice=None,
                               _resolved_active=True, _last_resolved=streams.Resolved("video", "audio"),
                               _recoveries=0, _combined=False)
        self.props = {"time-pos": 600, "seeking": True}
        p.backend.prop.side_effect = self.props.get
        for name in ("_is_online", "_mpv_busy", "_clear_seek", "_on_playback_restart", "_recover"):
            getattr(p, name).side_effect = getattr(MainWindow, name).__get__(p)
        MainWindow._do_seek(p, 1800)

    def test_early_position_and_old_restart_do_not_finish_new_seek(self):
        p = self.player
        MainWindow._on_position(p, 1800)
        self.props["seeking"] = False
        p._on_playback_restart()
        self.assertEqual(p._seek_target, 1800)
        self.props.update({"time-pos": 1799, "paused-for-cache": True})
        MainWindow._check_seek(p)
        MainWindow._check_seek(p)
        p.status.assert_called_once_with("30:00 konumu yükleniyor…", persistent=True)
        p._arm_audio_watchdog.assert_not_called()
        self.props["paused-for-cache"] = False
        with patch("builtins.print"):
            MainWindow._check_seek(p)
        self.assertIsNone(p._seek_target)
        self.assertEqual(p.position, 1799)
        p.toast.dismiss_message.assert_called_once_with("30:00 konumu yükleniyor…")
        p._arm_audio_watchdog.assert_called_once()
        p._recover.assert_not_called()

    def test_timeout_refreshes_once_at_last_requested_position(self):
        p = self.player
        MainWindow._check_seek(p)
        MainWindow._do_seek(p, 1200)
        p.position = 600
        p._seek_t0 -= SEEK_TIMEOUT
        with patch("builtins.print"):
            MainWindow._check_seek(p)
            MainWindow._check_seek(p)
        p.streams.invalidate.assert_called_once_with(WATCH)
        p._start.assert_called_once_with(WATCH, 1200, external=False)

    def test_pause_during_buffering_cancels_refresh(self):
        p = self.player
        MainWindow._check_seek(p)
        MainWindow._on_state(p, "paused")
        self.assertIsNone(p._seek_notice)
        self.assertIsNone(p._seek_target)
        MainWindow._check_seek(p)
        p._recover.assert_not_called()

    def test_live_or_local_media_are_not_reloaded(self):
        p = self.player
        p._last_resolved.live = True
        p._seek_t0 -= SEEK_TIMEOUT
        MainWindow._check_seek(p)
        p._recover.assert_not_called()
        p.source = "local.mp4"
        p._seek_timer.start.reset_mock()
        MainWindow._do_seek(p, 120)
        p._seek_timer.start.assert_not_called()
        p.backend.seek.assert_called_with(120, fast=False, exact=True)


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.player = Mock(source=WATCH, kind=media.VIDEO, _t={"open": 1, "load": 2},
                           _resolved_active=True, _recoveries=0, _combined=False, _pending_start=24,
                           _last_resolved=streams.Resolved("video", "audio"), _status_text="")
        self.player._track_timer.isActive.return_value = False
        self.player.backend.prop.return_value = {"w": 640, "h": 360}
        self.player.backend.tracks.side_effect = lambda kind: self.tracks.get(kind, [])
        self.tracks = {"audio": [{"selected": True}]}

    @patch("app.window.QTimer")
    def test_empty_then_audio_then_video_does_not_flash_music_logo(self, timer):
        self.tracks.clear()
        MainWindow._confirm_tracks(self.player)
        self.tracks["audio"] = [{"selected": True}]
        MainWindow._confirm_tracks(self.player)
        self.player.video.set_audio.assert_not_called()
        self.player._mark.assert_not_called()
        self.tracks["video"] = [{"selected": True}]
        MainWindow._confirm_tracks(self.player, final=True)
        self.player._mark.assert_called_once_with("file")
        self.player.video.set_audio.assert_called_once_with(None, self.player._accent)
        self.player._playback_failed.assert_not_called()

    def test_missing_audio_or_decoded_video_fails_after_grace_period(self):
        for video, audio, params in [(False, True, None), (True, False, {"w": 640}), (True, True, None)]:
            with self.subTest(video=video, audio=audio, params=params):
                self.tracks.update(video=[{"selected": video}], audio=[{"selected": audio}])
                self.player.backend.prop.return_value = params
                MainWindow._confirm_tracks(self.player, final=True)
                self.player._playback_failed.assert_called_once()
                self.player._playback_failed.reset_mock()
                self.player.video.set_audio.assert_not_called()

    @patch("app.window.QTimer")
    def test_audio_with_cover_stays_audio(self, timer):
        self.player.source = "local.mp3"
        self.tracks["video"] = [{"selected": True, "albumart": True}]
        MainWindow._confirm_tracks(self.player)
        self.player._apply_mode.assert_called_once_with(media.AUDIO)
        self.player.video.set_audio.assert_called_once_with(self.player.title_lbl.text(), self.player._accent)

    @patch("app.window.shutil.which", return_value=None)
    def test_combined_retry_is_bounded_without_external_yt_dlp(self, which):
        self.assertTrue(MainWindow._recover(self.player, "error"))
        self.assertTrue(self.player._combined)
        self.player._start.assert_called_once_with(WATCH, 24, external=False)
        self.assertFalse(MainWindow._recover(self.player, "error"))
        self.player._start.assert_called_once()

    def test_stale_prefetch_cannot_override_retry_or_stop(self):
        self.player._pending_stream = (WATCH, streams.COMBINED_FORMAT)
        MainWindow._on_stream_done(self.player, WATCH, "old", streams.Resolved("old"))
        MainWindow._on_stream_failed(self.player, WATCH, "old", "old")
        self.player._pending_stream = None
        MainWindow._on_stream_done(self.player, WATCH, streams.COMBINED_FORMAT, streams.Resolved("late"))
        self.player._play_resolved.assert_not_called()
        self.player._playback_failed.assert_not_called()

    def test_timeout_stops_playback_and_clears_cover(self):
        p = self.player
        p._pending_stream = (WATCH, "normal")
        p._resolved_active = False
        p._t = {"open": 1}
        p._recover.return_value = False
        p._find_row.return_value = 0
        p.queue_list.count.return_value = 0
        p.playlist.count.return_value = 1
        p._stop.side_effect = lambda: MainWindow._stop(p)
        p._playback_failed.side_effect = lambda reason: MainWindow._playback_failed(p, reason)
        MainWindow._open_timed_out(p)
        p.backend.stop.assert_called_once()
        p.video.set_audio.assert_called_once_with(None)
        self.assertIsNone(p._pending_stream)
        self.assertFalse(p._t)
        p.backend.message.assert_called_with("Bağlantı zaman aşımına uğradı.")
        p._skip_invalid.assert_not_called()

    def test_combined_retry_uses_the_bundled_resolver(self):
        p = self.player
        p._combined = True
        p.streams.request.return_value = None
        MainWindow._start(p, WATCH, 24)
        p.streams.request.assert_called_once_with(WATCH, streams.COMBINED_FORMAT)
        self.assertEqual(p._pending_stream, (WATCH, streams.COMBINED_FORMAT))
        p.backend.load.assert_not_called()
