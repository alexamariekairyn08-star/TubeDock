import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path("host").resolve()))
import engine as e


def ff(*args):
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *args], check=True
    )


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    audio = root / "en.m4a"
    ff("-f", "lavfi", "-i", "sine=frequency=220:duration=1", "-c:a", "aac", str(audio))
    for w, h, rate in [(3840, 2160, 60), (7680, 4320, 24)]:
        video = root / f"{h}.mp4"
        ff(
            "-f",
            "lavfi",
            "-i",
            f"testsrc2=size={w}x{h}:rate={rate}:duration=1",
            "-c:v",
            "hevc_videotoolbox",
            "-allow_sw",
            "0",
            "-q:v",
            "65",
            str(video),
        )
        streams = {"v": (video, {}), "a": (audio, {"name": "English", "lang": "en"})}
        for preset in ["auto", "mp4"] if h == 2160 else ["auto", "mkv"]:
            f, op = e.render(
                streams,
                ("v", ["a"]),
                preset,
                root / f"res{h}-{preset}",
                1,
                lambda *a: None,
            )
            s = e.probe(f)["video"][0]
            assert (s["width"], s["height"], s["avg_frame_rate"]) == (
                w,
                h,
                str(rate) + "/1",
            )
            if preset == "mp4":
                assert op == "h264_videotoolbox"
            ff("-xerror", "-i", str(f), "-map", "0:v", "-map", "0:a", "-f", "null", "-")
            print("PASS", w, h, rate, preset, op, flush=True)
