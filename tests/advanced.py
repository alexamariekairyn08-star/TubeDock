"""Offline synthetic regression fixtures for the 3.0 output pipeline."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from media import fixtures
from yt_dlp import YoutubeDL

sys.path.insert(0, str(Path("host").resolve()))
import engine
import extras


def ff(*args):
    return subprocess.check_output(
        ["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)]
    )


def probe(path):
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-show_chapters",
                "-of",
                "json",
                path,
            ]
        )
    )


def run(root, info):
    out = root / "output"
    ff(
        "-i",
        root / "picture.mp4",
        "-c:v",
        "libsvtav1",
        "-preset",
        "8",
        "-threads",
        "4",
        root / "source.mp4",
    )
    cover = ff(
        "-i",
        root / "picture.mp4",
        "-frames:v",
        "1",
        "-c:v",
        "mjpeg",
        "-f",
        "image2pipe",
        "pipe:1",
    )
    vtt = b"WEBVTT\n\n00:00:00.123 --> 00:00:01.250\nTest &amp; one\n\n00:00:02.000 --> 00:00:02.900\nEnd\n"
    track = [
        {"ext": "vtt", "url": "https://www.youtube.com/api/timedtext", "name": "Test"}
    ]
    info.update(
        channel="TubeDock",
        upload_date="20261231",
        description="Info = text #1",
        thumbnail="https://i.ytimg.com/test.jpg",
        subtitles={"en": track},
        automatic_captions={"zh-Hans": track},
        chapters=[
            {"start_time": 0, "end_time": 1.5, "title": "One"},
            {"start_time": 1.5, "end_time": 3, "title": "Two"},
        ],
    )
    video = info["formats"][-1]
    video.update(
        vcodec="av01",
        filesize=(root / "source.mp4").stat().st_size,
        url=video["url"].replace("picture.mp4", "source.mp4"),
    )
    keys = {x["format_id"]: engine.summary(x)["key"] for x in info["formats"]}
    req = {
        "action": "save",
        "id": info["id"],
        "video": keys["picture.mp4"],
        "audios": [keys["zh.webm"]],
        "mode": "full",
        "preset": "smart",
    }
    opts = {
        "cover": True,
        "subs": ["manual.en", "auto.zh-Hans"],
        "embed": True,
        "separate": True,
        "clip": [0.5, 2.5],
    }
    with (
        YoutubeDL({"quiet": True, "noprogress": True, "logger": engine.Quiet()}) as ydl,
        patch.object(
            extras,
            "read_asset",
            side_effect=lambda *args: cover if len(args) == 4 else vtt,
        ),
    ):
        ydl.extract_info = lambda *a, **kw: info

        def job(**args):
            ydl._progress_hooks.clear()
            r = engine.process({**req, **args}, ydl, out, lambda *a: None)
            return [out / f for f in r["files"]]

        f = job()[0]
        s = probe(f)
        assert f.suffix == ".mp4"
        assert [
            x["codec_name"]
            for x in s["streams"]
            if x["codec_type"] in ("video", "audio")
        ] == (["av1", "aac"] if engine.supports_av1_mp4() else ["hevc", "aac"])
        assert s["streams"][0]["codec_tag_string"] == ("av01" if engine.supports_av1_mp4() else "hvc1")
        assert s["format"]["tags"]["title"] == info["title"]
        print("PASS AV1 MP4 + Opus to native AV1 or HEVC / AAC MP4 and title")
        f, en, _zh, jpg = job(options=opts)
        s = probe(f)
        assert (
            len(s["chapters"]) == 2
            and abs(float(s["chapters"][1]["start_time"]) - 1) < 0.03
        ), s["chapters"]
        assert [
            x["tags"]["language"] for x in s["streams"] if x["codec_type"] == "subtitle"
        ] == ["eng", "zho"]
        assert abs(float(s["format"]["duration"]) - 2) < 0.1
        assert "00:00:00,000 --> 00:00:00,750" in en.read_text()
        assert jpg.read_bytes()[:2] == b"\xff\xd8"
        print(
            "PASS timeline, chapters, two embedded subtitle tracks, separate SRT files, JPEG"
        )
        assets = job(mode="assets", preset="auto", video=None, audios=[], options=opts)
        assert [f.suffix for f in assets] == [".srt", ".srt", ".jpg"]
        print("PASS assets without media")
        for preset in ["webm", "mkv"]:
            f = job(preset=preset, options={"subs": ["manual.en"], "embed": True})[0]
            assert len(engine.probe(f)["subtitle"]) == 1
            print("PASS selectable subtitles", preset)
        ydl.extract_info = lambda *a, **kw: {"entries": [info] * 51}
        page = extras.playlist({"list": "PLtest", "page": 2}, ydl)
        assert (
            page["more"]
            and len(page["items"]) == 50
            and page["items"][0]["index"] == 51
        )
        print("PASS playlist pagination")


with tempfile.TemporaryDirectory() as tmp:
    server, info = fixtures(tmp)
    try:
        run(Path(tmp), info)
    finally:
        server.shutdown()
