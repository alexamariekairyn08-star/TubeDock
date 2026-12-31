import functools
import http.server
import json
import subprocess
import threading
from pathlib import Path


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def fixtures(root):
    root = Path(root)

    def make(name, *args):
        subprocess.run(
            ["ffmpeg", "-y", "-nostdin", "-v", "error", *args, str(root / name)],
            check=True,
        )

    video = ["-f", "lavfi", "-i", "testsrc2=duration=3:size=640x360:rate=24"]
    make(
        "picture.mp4",
        *video,
        "-c:v",
        "h264_videotoolbox",
        "-allow_sw",
        "0",
        "-q:v",
        "65",
    )
    make("picture.webm", *video, "-c:v", "libvpx-vp9", "-speed", "6")
    make(
        "hdr.mp4",
        *video,
        "-c:v",
        "libx265",
        "-x265-params",
        "log-level=error:pools=2:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc",
        "-pix_fmt",
        "yuv420p10le",
        "-profile:v",
        "main10",
        "-color_primaries",
        "bt2020",
        "-color_trc",
        "smpte2084",
        "-colorspace",
        "bt2020nc",
        "-crf",
        "28",
    )
    make("en.m4a", "-f", "lavfi", "-i", "sine=f=330:d=3", "-c:a", "aac")
    make("zh.webm", "-f", "lavfi", "-i", "sine=f=660:d=3", "-c:a", "libopus")
    make(
        "mux.mp4",
        "-i",
        str(root / "picture.mp4"),
        "-i",
        str(root / "en.m4a"),
        "-c",
        "copy",
    )
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Handler, directory=str(root))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def stream(file, v="none", a="none", lang="und", note=""):
        size = (root / file).stat().st_size
        info = {
            "url": f"http://127.0.0.1:{server.server_port}/{file}",
            "protocol": "http",
            "ext": file.split(".")[-1],
            "format_id": file,
            "vcodec": v,
            "acodec": a,
            "language": lang,
            "format_note": note,
            "filesize": size,
        }
        if v != "none":
            info.update(
                width=640,
                height=360,
                fps=24,
                dynamic_range="HDR10" if file == "hdr.mp4" else "SDR",
            )
        if a != "none":
            info.update(audio_channels=1, abr=96)
        return info

    info = {
        "id": "test0000001",
        "title": "色彩与声道测试 / TubeDock",
        "duration": 3,
        "formats": [
            stream("mux.mp4", "avc1", "mp4a", "en"),
            stream("zh.webm", a="opus", lang="zh-Hans", note="普通话 (default)"),
            stream("en.m4a", a="mp4a", lang="en", note="English (original)"),
            stream("hdr.mp4", "hvc1"),
            stream("picture.webm", "vp9"),
            stream("picture.mp4", "avc1"),
        ],
    }
    (root / "fixture.json").write_text(json.dumps(info))
    return server, info
