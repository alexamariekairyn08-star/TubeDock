"""Exercise two long VOD downloads, mid-stream disconnect and final mux locally."""

import re
import socket
import subprocess
import sys
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path("host").resolve()))
import engine
from transfer import CHUNK

duration = 1577


class Media(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.server.sources[self.path]
        length = path.stat().st_size
        a, b = map(int, re.findall(r"\d+", self.headers["Range"]))
        b = min(b, length - 1)
        self.send_response(206)
        self.send_header("Content-Range", f"bytes {a}-{b}/{length}")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(a)
            if self.path == "/video" and a == length // 2 // CHUNK * CHUNK:
                self.wfile.write(f.read(512 * 1024))
                self.connection.shutdown(socket.SHUT_RDWR)
                return
            self.wfile.write(f.read(b - a + 1))


class Feed:
    def add_progress_hook(self, h):
        pass

    def extract_info(self, url, download):
        return self.info


def ff(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", *args], check=True)


def run(root, server):
    audio = root / "sound.m4a"
    ff(
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=350:duration={duration}",
        "-c:a",
        "aac",
        str(audio),
    )
    for w, h in [(3840, 1920), (2560, 1280)]:
        with tempfile.TemporaryDirectory(dir=root) as work:
            folder = Path(work)
            video = folder / "video.mp4"
            clip = folder / "clip.mp4"
            ff(
                "-f",
                "lavfi",
                "-i",
                f"testsrc2=size={w}x{h}:duration=1:rate=30",
                "-c:v",
                "hevc_videotoolbox",
                "-allow_sw",
                "0",
                "-b:v",
                "4500k",
                str(clip),
            )
            ff(
                "-stream_loop",
                str(duration - 1),
                "-i",
                str(clip),
                "-c",
                "copy",
                str(video),
            )
            server.sources = {"/video": video, "/audio": audio}
            formats = []
            for name, path in server.sources.items():
                v = name == "/video"
                formats.append(
                    {
                        "format_id": name,
                        "url": f"http://127.0.0.1:{server.server_port}{name}",
                        "protocol": "http",
                        "filesize": path.stat().st_size,
                        "vcodec": "hevc" if v else "none",
                        "acodec": "none" if v else "aac",
                        "height": h if v else None,
                        "width": w if v else None,
                        "ext": "mp4" if v else "m4a",
                    }
                )
            feed = Feed()
            feed.info = {
                "id": "test0000001",
                "title": "Long synthetic test",
                "duration": duration,
                "formats": formats,
            }
            events = []
            request = {
                "action": "quick",
                "mode": "full",
                "preset": "auto",
                "id": "test0000001",
                "uid": str(uuid.uuid4()),
                "lanes": 4,
                "_detail": lambda events=events, **m: events.append(m),
            }
            result = engine.process(request, feed, folder, lambda *a: None)
            out = folder / result["files"][0]
            info = engine.probe(out)
            assert len(info["video"]) == len(info["audio"]) == 1
            assert (info["video"][0]["width"], info["video"][0]["height"]) == (w, h)
            assert abs(info["duration"] - duration) < 0.1
            assert any("重试" in x.get("event", "") for x in events)
            assert any(x.get("lanes") == 4 for x in events)
            assert not list(folder.glob(".tubedock-*"))
            ff(
                "-sseof",
                "-3",
                "-i",
                str(out),
                "-map",
                "0:v",
                "-map",
                "0:a",
                "-f",
                "null",
                "-",
            )
            print(
                "PASS",
                w,
                h,
                info["duration"],
                out.stat().st_size,
                "bytes, 4 lanes, disconnect, recovery, mux, tail decode",
                flush=True,
            )


with (
    tempfile.TemporaryDirectory() as tmp,
    ThreadingHTTPServer(("127.0.0.1", 0), Media) as service,
):
    threading.Thread(target=service.serve_forever, daemon=True).start()
    try:
        run(Path(tmp), service)
    finally:
        service.shutdown()
