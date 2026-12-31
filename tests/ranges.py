import hashlib
import json
import re
import socket
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

sys.path.insert(0, str(Path("host").resolve()))
import transfer as t

sample = bytes(range(251)) * 75000


class Source(BaseHTTPRequestHandler):
    mode = "normal"
    seen: ClassVar[list] = []
    active = 0
    peak = 0

    def log_message(self, *args):
        pass

    def do_GET(self):
        a, b = map(int, re.findall(r"\d+", self.headers["Range"]))
        b = min(b, len(sample) - 1)
        cls = type(self)
        cls.seen.append((a, b))
        if cls.mode == "forbidden" and self.path == "/stream":
            self.send_error(403)
            return
        if cls.mode == "expiry" and a >= t.CHUNK and self.path == "/stream":
            self.send_error(403)
            return
        if cls.mode in (403, 429, 200):
            self.send_error(cls.mode)
            return
        self.send_response(206)
        self.send_header(
            "Content-Range", f"bytes {a + int(cls.mode == 'bad')}-{b}/{len(sample)}"
        )
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        if cls.mode == "break" and b > 65535:
            cls.mode = "normal"
            self.wfile.write(sample[a : a + 512 * 1024])
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        cls.active += 1
        cls.peak = max(cls.active, cls.peak)
        try:
            for p in range(a, b + 1, 128 * 1024):
                self.wfile.write(sample[p : min(p + 128 * 1024, b + 1)])
                time.sleep(0.003)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            cls.active -= 1


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Source)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.fmt = {
            "url": f"http://127.0.0.1:{cls.server.server_port}/stream",
            "filesize": len(sample),
        }

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / "test.bin"
        Source.seen.clear()
        Source.mode = "normal"
        self.events = []

    def fetch(self, n=4, check=lambda: None):
        t.fetch(self.fmt, self.dest, n, lambda *a: self.events.append(a), check)
        self.assertEqual(
            hashlib.sha256(sample).digest(),
            hashlib.sha256(self.dest.read_bytes()).digest(),
        )

    def test_parallel(self):
        self.fetch()
        self.assertGreater(Source.peak, 1)

    def test_reset(self):
        Source.mode = "break"
        self.fetch()
        self.assertTrue(any(x[3] for x in self.events))
        self.assertTrue(any(a % t.CHUNK for a, b in Source.seen))

    def test_resume(self):
        def check():
            if self.events and self.events[-1][0] > t.CHUNK + 512 * 1024:
                raise t.Stop("pause")

        with self.assertRaises(t.Stop):
            self.fetch(1, check)
        self.assertEqual(
            json.loads(Path(str(self.dest) + ".json").read_text())["done"], [0]
        )
        Source.seen.clear()
        self.fetch()
        self.assertNotIn((0, t.CHUNK - 1), Source.seen)

    def test_partial_block_and_corruption(self):
        def pause():
            if self.events and self.events[-1][0] >= t.CHUNK + 524288:
                raise t.Stop("pause")

        with self.assertRaises(t.Stop):
            self.fetch(1, pause)
        with Path(str(self.dest) + ".ranges").open("r+b") as disk:
            disk.write(b"broken")
        Source.seen.clear()
        self.fetch(2)
        self.assertIn((0, t.CHUNK - 1), Source.seen)
        self.assertIn((t.CHUNK + 524288, 2*t.CHUNK - 1), Source.seen)
        self.assertNotIn((t.CHUNK, 2*t.CHUNK - 1), Source.seen)

    def test_bad_checkpoint(self):
        Path(str(self.dest) + ".json").write_text("[]")
        with Path(str(self.dest) + ".ranges").open("wb") as disk:
            disk.truncate(len(sample))
        self.fetch()

    def test_renew_url(self):
        import engine

        Source.mode = "expiry"

        class Feed:
            reads = 0

            def add_progress_hook(self, h):
                pass

            def extract_info(inner, url, download):
                inner.reads += 1
                f = {
                    **self.fmt,
                    "format_id": "test",
                    "protocol": "http",
                    "ext": "mp4",
                    "height": 1080,
                    "width": 1920,
                    "vcodec": "avc1",
                    "acodec": "none",
                }
                if inner.reads > 1:
                    f["url"] += "-renewed"
                return {"id": "test0000001", "title": "sample", "formats": [f]}

        feed = Feed()
        key = engine.summary(feed.extract_info("", False)["formats"][0])["key"]
        feed.reads = 0
        request = {
            "id": "test0000001",
            "action": "save",
            "mode": "video",
            "preset": "auto",
            "video": key,
            "audios": [],
            "lanes": 1,
            "_detail": lambda **m: self.events.append(m),
        }
        with patch.object(
            engine,
            "probe",
            return_value={
                "video": [{"height": 1080, "width": 1920, "codec_name": "h264"}],
                "audio": [],
                "duration": 12,
            },
        ):
            result = engine.process(request, feed, self.dest.parent, lambda *a: None)
        self.assertEqual(feed.reads, 2)
        self.assertEqual(Source.seen.count((0, t.CHUNK - 1)), 1)
        self.assertTrue(any("403" in m.get("event", "") for m in self.events))
        self.assertEqual((self.dest.parent / result["files"][0]).read_bytes(), sample)

    def test_parse_retry_and_pause(self):
        import engine
        from unittest.mock import Mock
        feed = Mock()
        feed.extract_info.side_effect = [
            engine.DownloadError("HTTP Error 503"),
            {"id": "test0000001", "title": "ok", "formats": [
                {**self.fmt, "format_id": "x", "vcodec": "avc1", "ext": "mp4"}
            ]},
        ]
        req = {"action": "inspect", "id": "test0000001"}
        res = engine.process(req, feed, self.dest.parent, lambda *a: None)
        self.assertEqual(res["title"], "ok")
        self.assertEqual(feed.extract_info.call_count, 2)
        feed.extract_info.side_effect = engine.DownloadError("HTTP Error 503")
        req["_check"] = Mock(side_effect=[None, t.Stop("pause")])
        with self.assertRaises(t.Stop):
            engine.process(req, feed, self.dest.parent, lambda *a: None)
        self.assertEqual(feed.extract_info.call_count, 3)

    def test_same_quality(self):
        from unittest.mock import Mock

        import engine

        Source.mode = "forbidden"
        for w, h in [(3840, 1920), (2560, 1280)]:
            src = {
                **self.fmt,
                "format_id": "main",
                "protocol": "http",
                "ext": "mp4",
                "height": h,
                "width": w,
                "vcodec": "av01",
                "acodec": "none",
                "fps": 24,
                "dynamic_range": "SDR",
            }
            alt = {
                **src,
                "format_id": "alt",
                "url": src["url"] + "-alternate",
                "vcodec": "vp9",
                "ext": "webm",
            }
            other = [
                {**alt, "format_id": k, k: v}
                for k, v in [("height", 960), ("fps", 60), ("dynamic_range", "HDR10")]
            ]
            info = {
                "id": "test0000001",
                "title": "sample",
                "formats": [src, alt, *other],
            }
            rows = engine.catalog(info)
            item = engine.summary(src)
            key = item["key"]
            self.assertEqual(
                [f for _, f in engine.equivalent_sources(rows, item, {key})], [alt]
            )
            feed = Mock(params={})
            feed.extract_info.return_value = info
            req = {
                "id": info["id"],
                "action": "save",
                "mode": "video",
                "preset": "smart",
                "video": key,
                "audios": [],
                "_detail": lambda **m: self.events.append(m),
            }

            def render(inputs, *args, key=key, **kwargs):
                path, meta = inputs[key]
                self.assertEqual(meta["v"], "vp9")
                return path, "test"

            with (
                patch.object(
                    engine,
                    "probe",
                    return_value={
                        "video": [{"width": w, "height": h}],
                        "duration": 12,
                        "audio": [],
                    },
                ),
                patch.object(engine, "render", render),
            ):
                result = engine.process(req, feed, self.dest.parent, lambda *a: None)
            self.assertEqual(
                (self.dest.parent / result["files"][0]).read_bytes(), sample
            )
            self.assertEqual(feed.extract_info.call_count, 2)
            self.assertTrue(
                any("切换至同分辨率" in m.get("event", "") for m in self.events)
            )

    def test_changed_identity(self):
        def check():
            if self.events and self.events[-1][0] > t.CHUNK + 512 * 1024:
                raise t.Stop("pause")

        with self.assertRaises(t.Stop):
            self.fetch(1, check)
        ledger = Path(str(self.dest) + ".json")
        record = json.loads(ledger.read_text())
        record["identity"][1] = "replaced"
        ledger.write_text(json.dumps(record))
        Source.seen.clear()
        self.fetch()
        self.assertIn((0, t.CHUNK - 1), Source.seen)

    def test_server(self):
        for mode, exc in [
            (200, t.Unsupported),
            (403, t.Refresh),
            (429, t.Fault),
            ("bad", t.Unsupported),
        ]:
            with self.subTest(mode=mode):
                Source.mode = mode
                with self.assertRaises(exc):
                    self.fetch()
                self.assertFalse(self.dest.exists())

    def test_benchmark(self):
        a, b = t.benchmark(self.fmt, self.dest.parent, lambda: None, lambda *a: None)
        print("LAN synthetic MiB/s", a, b)
        self.assertGreater(b, a)


if __name__ == "__main__":
    unittest.main(verbosity=2)
