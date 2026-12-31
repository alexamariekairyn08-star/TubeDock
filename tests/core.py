import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path("host").resolve()))
from unittest.mock import patch

import engine as e
from media import fixtures
from yt_dlp import YoutubeDL


class Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.server, cls.info = fixtures(cls.root)
        cls.out = cls.root / "downloads"
        cls.key = {f["format_id"]: e.summary(f)["key"] for f in cls.info["formats"]}

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.temp.cleanup()

    def job(self, video="picture.mp4", audio=("en.m4a",), preset="auto", quick=False):
        request = {
            "id": self.info["id"],
            "action": "quick" if quick else "save",
            "mode": "audio" if not video else ("full" if audio else "video"),
            "preset": preset,
            "video": self.key.get(video),
            "audios": [self.key[k] for k in audio],
        }
        with YoutubeDL({"quiet": True, "noprogress": True, "logger": e.Quiet()}) as ydl:
            ydl.extract_info = lambda *a, **k: self.info
            result = e.process(request, ydl, self.out, lambda *s: None)
        files = [self.out / f for f in result["files"]]
        self.assertFalse(list(self.out.glob(".work-*")))
        return files, e.probe(files[0]), result["method"]

    def test_quick(self):
        _files, m, op = self.job(quick=True)
        self.assertEqual(m["video"][0]["codec_name"], "h264")
        self.assertEqual(m["audio"][0]["tags"]["language"], "eng")
        self.assertEqual(op, "无损封装")

    def test_native(self):
        for v, a, src in [
            ("picture.mp4", [], "picture.mp4"),
            (None, ["zh.webm"], "zh.webm"),
            ("mux.mp4", ["mux.mp4"], "mux.mp4"),
        ]:
            with self.subTest(src=src):
                files, _m, _op = self.job(v, a)
                self.assertEqual(files[0].read_bytes(), (self.root / src).read_bytes())

    def test_audio(self):
        for fmt, codec in [
            ("aac", "aac"),
            ("mp3", "mp3"),
            ("opus", "opus"),
            ("flac", "flac"),
            ("wav", "pcm_s24le"),
        ]:
            with self.subTest(fmt=fmt):
                files, m, _op = self.job(None, ["en.m4a", "zh.webm"], fmt)
                self.assertEqual(len(files), 2)
                for f in files:
                    m = e.probe(f)
                    self.assertFalse(m["video"])
                    self.assertEqual(m["audio"][0]["codec_name"], codec)

    def test_service_unavailable(self):
        error = e.DownloadError("HTTP Error 503: Service Unavailable")
        req = {"id": self.info["id"], "action": "inspect"}
        with (
            patch.object(e.YoutubeDL, "extract_info", side_effect=error),
            self.assertRaisesRegex(e.Problem, "HTTP 503"),
        ):
            e.handle(req, lambda *a: None)

    def test_multi(self):
        for preset, ext in [
            ("auto", ".mkv"),
            ("mp4", ".mp4"),
            ("mkv", ".mkv"),
            ("webm", ".webm"),
        ]:
            with self.subTest(preset=preset):
                files, m, op = self.job("picture.mp4", ["zh.webm", "en.m4a"], preset)
                self.assertEqual(files[0].suffix, ext)
                self.assertEqual(
                    [s["tags"]["language"] for s in m["audio"]], ["zho", "eng"]
                )
                self.assertEqual(
                    [s["disposition"]["default"] for s in m["audio"]], [1, 0]
                )
                if preset == "mp4":
                    self.assertEqual(op, "aac")

    def test_vt(self):
        for preset, codec in [("mp4", "h264"), ("hevc", "hevc")]:
            with self.subTest(preset=preset):
                _files, m, op = self.job("picture.webm", ["zh.webm"], preset)
                self.assertIn(codec + "_videotoolbox", op)
                self.assertEqual(m["video"][0]["codec_name"], codec)
                self.assertEqual(m["audio"][0]["codec_name"], "aac")

    def test_vt_fallback(self):
        real = e.subprocess.run

        def no_hardware(cmd, *args, **kwargs):
            if "h264_videotoolbox" in cmd:
                return e.subprocess.CompletedProcess(
                    cmd, 1, stderr=b"encoder unavailable"
                )
            return real(cmd, *args, **kwargs)

        with patch.object(e.subprocess, "run", side_effect=no_hardware):
            _files, m, op = self.job("picture.webm", ["en.m4a"], "mp4")
            self.assertIn("libx264", op)
            self.assertEqual(m["video"][0]["codec_name"], "h264")

    def test_hdr(self):
        for preset, trc in [("mkv", "smpte2084"), ("mp4", "bt709")]:
            with self.subTest(preset=preset):
                _files, m, _op = self.job("hdr.mp4", ["en.m4a"], preset)
                self.assertEqual(m["video"][0]["color_transfer"], trc)

    def test_separate(self):
        _, m, _ = self.job("mux.mp4", [])
        self.assertFalse(m["audio"])
        _f, m, _op = self.job(None, ["mux.mp4"])
        self.assertFalse(m["video"])

    def test_collision(self):
        f, _, _ = self.job()
        f2, _m, _op = self.job()
        self.assertNotEqual(f, f2)
        self.assertTrue(f[0].exists())

    def test_session(self):
        from yt_dlp.cookies import YoutubeDLCookieJar

        jar = YoutubeDLCookieJar()
        e.attach_session(
            jar,
            [{"domain": ".youtube.com", "name": "LOGIN_INFO", "value": "test-only"}],
        )
        self.assertTrue(jar.get_cookie_header("https://www.youtube.com/"))
        self.assertFalse(jar.get_cookie_header("https://google.com/"))
        self.assertFalse(jar.get_cookie_header("http://www.youtube.com/"))
        self.assertIsNone(jar.filename)
        with self.assertRaises(e.Problem):
            e.attach_session(
                jar, [{"domain": ".example.com", "name": "x", "value": "test-only"}]
            )

    def test_invalid(self):
        with self.assertRaises(e.Problem):
            e.verify(self.root / "picture.mp4", None, 1, 3)
        with self.assertRaises(e.Problem):
            e.verify(self.root / "en.m4a", None, 1, 60)
        with self.assertRaises(e.Problem):
            e.process({"action": "inspect", "id": "../bad"}, None, None, None)
        with self.assertRaises(e.Problem):
            e.choose(
                {},
                {
                    "action": "save",
                    "mode": "full",
                    "preset": "auto",
                    "video": "gone",
                    "audios": ["invalid"],
                },
            )
        with self.assertRaises(e.Problem):
            e.catalog(
                {"formats": [{"has_drm": True, "url": "protected", "vcodec": "avc1"}]}
            )

    def test_failure_cleanup(self):
        with patch.object(e, "verify", side_effect=e.Problem("test")):
            before = list(self.out.glob("*"))
            with self.assertRaises(e.Problem):
                self.job()
            self.assertEqual(before, list(self.out.glob("*")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
