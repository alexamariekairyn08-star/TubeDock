"""TubeDock. Resolve stream URLs locally and validate destination settings."""

import ctypes
import errno
import functools
import hashlib
import http.cookiejar
import json
import os
import platform
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import extras
import transfer
from yt_dlp import YoutubeDL
from yt_dlp.networking.exceptions import HTTPError, TransportError
from yt_dlp.utils import DownloadError

HOME = Path.home() / "Downloads" / "TubeDock"
BIN = "/opt/homebrew/bin/"
NODE = "/opt/homebrew/opt/node@24/bin/node"
PRESETS = {
    "full": {"smart", "auto", "mp4", "hevc", "mkv", "webm"},
    "video": {"smart", "auto", "mp4", "hevc", "mkv", "webm"},
    "audio": {"auto", "aac", "opus", "mp3", "flac", "wav"},
}
LANG = {
    "en": "eng",
    "zh": "zho",
    "ja": "jpn",
    "ko": "kor",
    "fr": "fra",
    "es": "spa",
    "de": "de",
    "ru": "rus",
    "ar": "ara",
    "pt": "por",
    "it": "ita",
    "hi": "hin",
    "tr": "tur",
    "vi": "vie",
    "id": "ind",
    "nl": "nld",
    "sv": "swe",
    "pl": "pol",
    "th": "tha",
    "uk": "ukr",
    "yue": "yue",
    "cmn": "cmn",
    "fa": "fas",
}


class Problem(Exception):
    pass


class Quiet:
    def debug(self, msg):
        pass

    def warning(self, msg):
        if hasattr(self, "event") and (
            "retry" in msg.lower() or "http error" in msg.lower()
        ):
            self.event(event="引擎 · " + transfer.reason(msg))

    def error(self, msg):
        pass


def clean(s):
    return (
        re.sub(r"[\x00-\x1f/\\:\u202a-\u202e\u2066-\u2069]", "_", s).strip(" .")
        or "TubeDock"
    )


def summary(f):
    v, a = f.get("vcodec"), f.get("acodec")
    if f.get("has_drm") or not f.get("url") or f.get("ext") in ("mhtml", "none"):
        return
    has_v, has_a = v not in (None, "none"), a not in (None, "none")
    if not (has_v or has_a):
        return
    name = str(f.get("format_note") or "")[:160]
    lang = str(f.get("language") or "und")[:32]
    sig = [
        f.get(k)
        for k in (
            "format_id",
            "language",
            "format_note",
            "height",
            "width",
            "fps",
            "vcodec",
            "acodec",
            "ext",
        )
    ]
    return {
        "key": hashlib.sha256(json.dumps(sig).encode()).hexdigest()[:20],
        "video": has_v,
        "audio": has_a,
        "ext": f.get("ext"),
        "lang": lang,
        "name": name,
        "original": "original" in name.lower(),
        "default": "default" in name.lower(),
        "v": v,
        "a": a,
        "h": f.get("height"),
        "w": f.get("width"),
        "fps": f.get("fps"),
        "range": f.get("dynamic_range"),
        "channels": f.get("audio_channels"),
        "rate": f.get("abr") or f.get("tbr"),
        "size": f.get("filesize") or f.get("filesize_approx"),
    }


def catalog(info):
    if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
        raise Problem("当前仅支持已发布的点播视频。")
    rows = {}
    for f in reversed(info.get("formats") or []):
        item = summary(f)
        if item:
            rows[item["key"]] = (item, f)
    if not rows:
        raise Problem("没有可用的非受保护媒体流。")
    return rows


@functools.lru_cache(maxsize=8)
def supports_hw_decode(codec):
    fourcc = {"h264": "avc1", "hevc": "hvc1", "av1": "av01", "vp9": "vp09"}.get(codec)
    if not fourcc or platform.system() != "Darwin":
        return False
    try:
        vt = ctypes.CDLL("/System/Library/Frameworks/VideoToolbox.framework/VideoToolbox")
        fn = vt.VTIsHardwareDecodeSupported
        fn.argtypes = [ctypes.c_uint32]
        fn.restype = ctypes.c_bool
        return bool(fn(int.from_bytes(fourcc.encode("ascii"), "big")))
    except (AttributeError, OSError, ValueError):
        return False


def supports_av1_mp4():
    # Modern Apple Silicon/macOS AVFoundation can play Main-profile AV1 in MP4.
    # Use conservative capability detection, never assume support for all Macs.
    try:
        major = int(platform.mac_ver()[0].split(".")[0])
    except (ValueError, IndexError):
        return False
    return major >= 26 and platform.machine() == "arm64" and supports_hw_decode("av1")


def likely_native(item):
    codec = (item.get("v") or "").lower()
    return codec.startswith(("avc", "h264", "hev", "hvc")) or (
        codec.startswith(("av01", "av1")) and supports_av1_mp4()
    )


def choose(rows, request):
    items = [row[0] for row in rows.values()]
    mode, preset = request.get("mode"), request.get("preset")
    if mode not in PRESETS or preset not in PRESETS[mode]:
        raise Problem("不支持的导出格式。")
    video, audios = request.get("video"), request.get("audios", [])
    if request["action"] == "quick":
        if mode != "full":
            raise Problem("快速下载参数无效。")
        vs = [x for x in items if x["video"]]
        tracks = [x for x in items if x["audio"] and not x["video"]]
        if not tracks:
            vs = [x for x in vs if x["audio"]]
        if not vs:
            raise Problem("没有可用的完整音视频组合。")
        limit = request.get("height") or 0
        if limit:
            if limit not in {4320, 2160, 1440, 1080, 720, 480, 360}:
                raise Problem("无效的画质上限。")
            vs = [x for x in vs if x["h"] and min(x["h"], x["w"] or x["h"]) <= limit]
            if not vs:
                raise Problem("没有符合画质上限的规格。")
        best = max(vs, key=lambda x: ((x["h"] or 0) * (x["w"] or 0), x["fps"] or 0))
        if preset == "smart":
            # Keep the same size, cadence and dynamic range before preferring
            # a natively playable stream. Never silently reduce quality tier.
            peers = [x for x in vs if all(x[k] == best[k] for k in ("w", "h", "fps", "range"))]
            best = max(peers, key=lambda x: (likely_native(x), x is best, x.get("rate") or 0))
        video = best["key"]
        tracks = tracks or [best]
        audios = [
            max(
                tracks,
                key=lambda x: (
                    x["original"],
                    x["default"],
                    preset == "smart" and x["a"].startswith(("mp4a", "aac")),
                ),
            )["key"]
        ]
    if (
        not isinstance(audios, list)
        or not all(isinstance(k, str) for k in audios)
        or len(set(audios)) != len(audios)
        or not isinstance(video, (type(None), str))
    ):
        raise Problem("无效的音视频选择。")
    if (mode != "audio") != bool(video) or (mode != "video") != bool(audios):
        raise Problem("请检查画质和音轨选择。")
    for key, kind in ([(video, "video")] if video else []) + [
        (k, "audio") for k in audios
    ]:
        if key not in rows or not rows[key][0][kind]:
            raise Problem("该画质或音轨已变化，请刷新列表后重选。")
    return video, audios


def probe(file):
    p = subprocess.run(
        [
            BIN + "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(file),
        ],
        capture_output=True,
        check=False,
        timeout=90,
    )
    if p.returncode:
        raise Problem("媒体无法读取，文件可能不完整。")
    info = json.loads(p.stdout)
    return {
        k: [
            s
            for s in info["streams"]
            if s["codec_type"] == k and not s.get("disposition", {}).get("attached_pic")
        ]
        for k in ("video", "audio", "subtitle")
    } | {"duration": float(info["format"].get("duration") or 0)}


def verify(file, video, n, expected):
    media = probe(file)
    if len(media["video"]) != int(bool(video)) or len(media["audio"]) != n:
        raise Problem("校验失败，输出轨道数量不正确。")
    if video:
        s = media["video"][0]
        if (s["width"], s["height"]) != (video["width"], video["height"]):
            raise Problem("校验失败，分辨率发生变化。")
    durations = [media["duration"]] + [
        float(s["duration"])
        for s in media["video"] + media["audio"]
        if s.get("duration")
    ]
    if not durations[0] or (
        expected
        and any(
            abs(t - expected) > max(1.25, min(8, expected * 0.01)) for t in durations
        )
    ):
        raise Problem("校验失败，媒体时长异常。")
    return media


def audio_plan(preset, codec):
    if preset == "auto":
        return "copy", {"aac": "m4a", "opus": "opus", "vorbis": "ogg"}.get(codec, "mka")
    if preset in ("mp4", "hevc", "av1mp4", "aac"):
        return ("copy" if codec == "aac" else "aac"), "m4a"
    if preset in ("webm", "opus"):
        return (
            "copy"
            if codec == "opus" or (preset == "webm" and codec == "vorbis")
            else "libopus"
        ), "opus"
    if preset == "mkv":
        return "copy", "mka"
    return {"mp3": "libmp3lame", "flac": "flac", "wav": "pcm_s24le"}[preset], preset


def render(
    inputs,
    tracks,
    preset,
    dest,
    expected,
    emit,
    check=None,
    *,
    clip=None,
    subtitles=(),
    metadata=None,
):
    # inputs is an ordered map of unique source ids to downloaded files.
    vkey, keys = tracks
    meta = {k: probe(p) for k, (p, _) in inputs.items()}
    for m in meta.values():
        if expected and abs(m["duration"] - expected) > max(
            1.25, min(8, expected * 0.01)
        ):
            raise Problem("下载流时长不完整，未生成成品。")
    if (vkey and not meta[vkey]["video"]) or any(not meta[k]["audio"] for k in keys):
        raise Problem("源文件缺少所选轨道。")
    v = meta[vkey]["video"][0] if vkey else None
    vc = v["codec_name"] if v else None
    ac = [meta[k]["audio"][0]["codec_name"] for k in keys]
    if preset == "smart":
        # QuickTime-compatible MP4. Never silently substitute WebM for MP4.
        if (
            vc == "av1" and not clip and supports_av1_mp4()
            and v.get("profile") == "Main"
            and v.get("pix_fmt") in ("yuv420p", "yuv420p10le")
        ):
            preset = "av1mp4"  # internal only: copy video, normalize audio to AAC
        else:
            preset = (
                "mp4"
                if vc == "h264"
                and v.get("pix_fmt") == "yuv420p"
                and v.get("color_transfer") not in ("smpte2084", "arib-std-b67")
                else "hevc"
            )
    if clip:
        expected = clip[1] - clip[0]
        if not v and preset == "auto":
            preset = "aac"
    single = (
        len(inputs) == 1 and preset == "auto" and not (metadata or subtitles or clip)
    )
    if single:
        k = next(iter(inputs))
        if len(meta[k]["video"]) == int(bool(v)) and len(meta[k]["audio"]) == len(keys):
            file = inputs[k][0]
            verify(file, v, len(keys), expected)
            return file, "原始文件"
    enc = "copy"
    if v:
        if preset == "auto":
            if vc in ("vp8", "vp9", "av1") and all(c in ("opus", "vorbis") for c in ac):
                ext = "webm"
            elif vc in ("h264", "hevc", "av1") and all(c == "aac" for c in ac):
                ext = "mp4"
            else:
                ext = "mkv"
        else:
            ext = "mp4" if preset in ("hevc", "av1mp4") else preset
        if preset == "mp4" and (clip or vc != "h264" or v.get("pix_fmt") != "yuv420p"):
            enc = "h264_videotoolbox"
        if preset == "hevc" and (clip or vc != "hevc"):
            enc = "hevc_videotoolbox"
        if preset == "webm" and (clip or vc not in ("av1", "vp8", "vp9")):
            enc = "libvpx-vp9"
    else:
        ext = audio_plan(preset, ac[0])[1]
    out = dest.with_suffix("." + ext)
    args = []
    hw_decode = bool(
        v and enc.endswith("_videotoolbox") and supports_hw_decode(vc)
        # HDR tone-mapping operates on host frames and uses its existing path.
        and not (preset == "mp4" and v.get("color_transfer") in ("smpte2084", "arib-std-b67"))
    )
    for key, (p, _) in inputs.items():
        if hw_decode and key == vkey:
            args += ["-hwaccel", "videotoolbox"]
        if clip:
            args.extend(["-ss", str(clip[0])])
        args.extend(["-i", str(p)])
    ids = list(inputs)
    for path, _ in subtitles:
        args += ["-f", "srt", "-i", str(path)]
    if metadata:
        idx = str(len(inputs) + len(subtitles))
        args += [
            "-f",
            "ffmetadata",
            "-i",
            str(metadata),
            "-map_metadata",
            idx,
            "-map_chapters",
            idx,
        ]
    if clip:
        args += ["-t", f"{expected:.6f}"]
    if v:
        args += ["-map", f"{ids.index(vkey)}:v:0", "-c:v", enc]
    hdr = v and v.get("color_transfer") in ("smpte2084", "arib-std-b67")
    if enc.endswith("_videotoolbox"):
        args += ["-allow_sw", "0", "-q:v", "70"]
        if hdr and preset == "mp4":
            # FFmpeg 9 swscale handles transfer conversion on this Mac.
            args += [
                "-vf",
                "scale=out_transfer=linear:out_primaries=bt709,format=gbrpf32le,tonemap=mobius:desat=2,scale=in_transfer=linear:out_transfer=bt709:out_primaries=bt709:out_color_matrix=bt709,format=yuv420p",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-colorspace",
                "bt709",
            ]
        elif preset == "hevc" and (hdr or "10" in v.get("pix_fmt", "")):
            args += ["-pix_fmt", "p010le", "-profile:v", "main10"]
        else:
            args += ["-pix_fmt", "yuv420p"]
    elif enc == "libvpx-vp9":
        args += ["-row-mt", "1", "-cpu-used", "4", "-b:v", "0", "-crf", "25"]
    if ext == "mp4" and (
        enc == "hevc_videotoolbox" or (vc == "hevc" and enc == "copy")
    ):
        args += ["-tag:v", "hvc1"]
    if ext in ("mp4", "m4a"):
        args += ["-movflags", "+faststart"]
    ops = [enc] if v else []
    for i, k in enumerate(keys):
        codec, _ = audio_plan(preset, ac[i])
        if clip and codec == "copy":
            codec = "libopus" if preset in ("opus", "webm") else "aac"
        ops.append(codec)
        f = inputs[k][1]
        lang = f["lang"].split("-")[0].lower()
        tag = LANG.get(lang, lang if len(lang) == 3 else "und")
        name = f["lang"] + " · " + f["name"]
        args += [
            "-map",
            f"{ids.index(k)}:a:0",
            f"-c:a:{i}",
            codec,
            f"-metadata:s:a:{i}",
            "language=" + tag,
            f"-metadata:s:a:{i}",
            "title=" + name,
            f"-metadata:s:a:{i}",
            "handler_name=" + name,
            f"-disposition:a:{i}",
            "default" if not i else "0",
        ]
        if codec in ("aac", "libopus", "libmp3lame"):
            args += [f"-b:a:{i}", "256k" if codec != "libopus" else "192k"]
            if codec == "libmp3lame":
                args += [f"-ac:a:{i}", "2"]
    for i, (_, track) in enumerate(subtitles):
        code = track["lang"].split("-")[0].lower()
        tag = LANG.get(code, code if len(code) == 3 else "und")
        label = track["name"] + (" · 自动" if track["auto"] else "")
        codec = {"mp4": "mov_text", "webm": "webvtt", "mkv": "srt"}[ext]
        args += [
            "-map",
            f"{len(inputs) + i}:s:0",
            f"-c:s:{i}",
            codec,
            f"-metadata:s:s:{i}",
            "language=" + tag,
            f"-metadata:s:s:{i}",
            "title=" + label,
            f"-metadata:s:s:{i}",
            "handler_name=" + label,
            f"-disposition:s:{i}",
            "0",
        ]
    label = (
        "无损封装"
        if set(ops) == {"copy"}
        else " + ".join(dict.fromkeys(x for x in ops if x != "copy"))
    )
    emit("正在处理 · " + label, None)

    def run(options):
        cmd = [
            BIN + "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-v",
            "error",
            "-xerror",
            "-y",
            *options,
            str(out),
        ]
        if not hasattr(emit, "controlled"):
            return subprocess.run(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False
            )
        # FFmpeg reports media timestamps; never report fake percent on an
        # indeterminate mux/verification. Drain stdout while stderr goes to a file.
        cmd[1:1] = ["-progress", "pipe:1", "-stats_period", "0.5", "-nostats"]
        updates = queue.Queue()
        with tempfile.TemporaryFile() as errors, subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=errors, text=False
        ) as proc:
            def read_progress():
                values = {}
                for raw in proc.stdout:
                    key, _, value = raw.decode(errors="replace").strip().partition("=")
                    if key == "progress":
                        updates.put(values)
                        values = {}
                    else:
                        values[key] = value
            thread = threading.Thread(target=read_progress, daemon=True)
            thread.start()
            try:
                while proc.poll() is None or thread.is_alive() or not updates.empty():
                    check()
                    try:
                        row = updates.get(timeout=0.25)
                    except queue.Empty:
                        continue
                    try:
                        elapsed = max(0, int(row["out_time_us"]) / 1_000_000)
                        rate = float(row.get("speed", "0").rstrip("x") or "0")
                    except (KeyError, ValueError):
                        continue
                    if expected and elapsed and expected > 0:
                        value = min(0.99, elapsed / expected)
                        eta = max(0, round((expected - elapsed) / rate)) if rate > 0 else None
                        status = f"正在处理 · {label} · {value:.0%}"
                        if rate > 0:
                            status += f" · {rate:.2f}×"
                        if eta is not None:
                            status += f" · 约 {eta // 60} 分 {eta % 60} 秒"
                        emit(status, value)
                errors.seek(0)
                return subprocess.CompletedProcess(cmd, proc.wait(), stderr=errors.read())
            except BaseException:
                proc.kill()
                proc.wait()
                thread.join(timeout=1)
                raise

    p = run(args)
    if p.returncode and hw_decode:
        # Hardware decode can fail for individual profiles or FFmpeg builds.
        # Retain hardware encoding on retry, rather than falling straight to CPU.
        pos = args.index("-hwaccel")
        del args[pos:pos + 2]
        label += "（软件解码回退）"
        emit("正在处理 · " + label, None)
        p = run(args)
    if p.returncode and enc.endswith("_videotoolbox"):
        enc2 = "libx264" if preset == "mp4" else "libx265"
        pos = args.index(enc)
        args[pos : pos + 5] = [enc2, "-crf", "18", "-preset", "fast"]
        if "p010le" in args:
            args[args.index("p010le")] = "yuv420p10le"
        label = label.replace(enc, enc2 + " (软件回退)")
        emit("正在处理 · " + label, None)
        p = run(args)
    if p.returncode:
        raise Problem(
            "转换失败，请检查剩余空间或选择原生格式。"
            + p.stderr.decode(errors="replace")[-250:]
        )
    emit("正在校验轨道与时长", None)
    m = verify(out, v, len(keys), expected)
    if subtitles and len(m["subtitle"]) != len(subtitles):
        raise Problem("字幕轨道数量不符，请改用单独保存。")
    if preset in ("mp4", "hevc", "av1mp4", "aac") and any(
        a["codec_name"] != "aac" for a in m["audio"]
    ):
        raise Problem("音频编码校验失败。")
    if (
        v
        and preset in ("mp4", "hevc", "av1mp4")
        and m["video"][0]["codec_name"] != {"mp4": "h264", "hevc": "hevc", "av1mp4": "av1"}[preset]
    ):
        raise Problem("目标编码校验失败。")
    if (
        hdr
        and preset != "mp4"
        and m["video"][0].get("color_transfer") != v["color_transfer"]
    ):
        raise Problem("输出未保留 HDR 色彩标记，建议改选原生格式。")
    if hdr and preset == "mp4" and m["video"][0].get("color_transfer") != "bt709":
        raise Problem("HDR 转换校验失败，请使用原生或 HEVC。")
    return out, label


def publish(file, root, name):
    for i in range(10000):
        dst = root / (name + ("" if not i else f" ({i})") + file.suffix)
        try:
            os.link(file, dst)
            return dst.name
        except FileExistsError:
            continue
        except OSError as exc:
            if exc.errno not in (errno.EPERM, errno.ENOTSUP, errno.EXDEV):
                raise
            # Filesystems without hardlinks, e.g. some external volumes.
            try:
                with dst.open("xb"):
                    pass
            except FileExistsError:
                continue
            try:
                file.replace(dst)
            except OSError:
                dst.unlink(missing_ok=True)
                raise
            return dst.name
    raise Problem("文件重名过多，请清理目标文件夹。")


DEFAULT_NAME = "{title} [{id}]"


def location(setting):
    if not setting or setting == "~/Downloads/TubeDock":
        return HOME
    root = Path(setting).expanduser()
    if (
        not root.is_absolute()
        or any(x.startswith(".") and x != "." for x in root.parts)
        or not root.is_dir()
    ):
        raise Problem("请选择存在的普通下载目录。")
    if not root.resolve().is_relative_to(
        Path.home()
    ) and not root.resolve().is_relative_to("/Volumes"):
        raise Problem("请选择用户目录或外接磁盘。")
    return root.resolve()


def checkpoint(root, uid):
    if not re.fullmatch("[a-f0-9-]{36}", uid):
        raise Problem("无效任务编号")
    path = root / (".tubedock-" + uid)
    if path.is_symlink():
        raise Problem("暂存目录不安全")
    return path


def name_for(template, info, v, mode):
    fields = {
        "id": info["id"],
        "title": info["title"][:55],
        "channel": str(info.get("channel") or "YouTube")[:36],
        "quality": f"{v['w']}x{v['h']}" if v else "audio",
        "mode": mode,
        "date": info.get("upload_date") or "",
    }
    value = re.sub(
        r"\{([a-z]+)\}", lambda m: fields.get(m[1], m[0]), template or DEFAULT_NAME
    )
    return clean(value).encode()[:175].decode(errors="ignore")


def equivalent_sources(rows, original, used):
    # Keep the requested picture profile. Each representation has its own checkpoint.
    if (
        not original["video"]
        or original["audio"]
        or not original["w"]
        or not original["h"]
    ):
        return []

    def eligible(row):
        item, fmt = row
        return (
            item["key"] not in used
            and item["video"]
            and not item["audio"]
            and all(item[x] == original[x] for x in ("w", "h", "fps", "range", "lang"))
            and re.fullmatch("[a-z0-9]{1,8}", item["ext"] or "")
            and fmt.get("protocol")
            in ("http", "https", "m3u8_native", "http_dash_segments")
        )

    return sorted(
        filter(eligible, rows.values()),
        key=lambda row: (row[0]["v"] == original["v"], row[0]["rate"] or 0),
        reverse=True,
    )


def process(req, ydl, root, emit):
    if req.get("action") == "playlist":
        emit("正在读取播放列表", None)
        return extras.playlist(req, ydl)
    vid = req.get("id")
    if (
        not isinstance(vid, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid)
        or req.get("action") not in ("inspect", "quick", "save", "benchmark")
    ):
        raise Problem("无效的视频请求。")
    check = req.get("_check", lambda: None)
    detail = req.get("_detail", lambda **kw: None)

    def wait_retry(seconds):
        for _ in range(seconds * 10):
            check()
            time.sleep(0.1)

    def read():
        for attempt in range(3):
            try:
                return extract()
            except (DownloadError, TransportError, HTTPError) as exc:
                why = transfer.reason(exc)
                if attempt == 2 or "429" in why or any(
                    x in str(exc).lower() for x in ("sign in", "private video", "unavailable", "certificate")
                ):
                    raise
                detail(status="解析重试", event=f"解析 · {why} · 重试 {attempt+1}/2")
                wait_retry(2 ** attempt)

    def extract():
        check()
        info = ydl.extract_info(
            "https://www.youtube.com/watch?v=" + vid, download=False
        )
        check()
        if info.get("id") != vid:
            raise Problem("视频标识不一致。")
        return info, catalog(info)

    emit("正在读取可用画质和音轨", None)
    info, rows = read()
    if req["action"] == "inspect":
        return {
            "title": info["title"][:200],
            **extras.inspect(info),
            "signedIn": bool(req.get("session")),
            "duration": info.get("duration"),
            "formats": [dict(x[0], nativeSmart=likely_native(x[0])) if x[0]["video"] else x[0] for x in rows.values()],
            "macAv1": supports_av1_mp4(),
        }
    if req["action"] == "benchmark":
        fmt = rows.get(req.get("video"))
        if not fmt or not fmt[0]["video"] or fmt[0]["audio"]:
            raise Problem("测速请选择不含音频的独立视频流。")
        with tempfile.TemporaryDirectory() as workspace:
            return {"speeds": transfer.benchmark(fmt[1], Path(workspace), check, emit)}
    options = extras.options(req, info)
    assets = req.get("mode") == "assets" and req["action"] == "save"
    video, audios = (None, []) if assets else choose(rows, req)
    wanted = list(dict.fromkeys(([video] if video else []) + audios))
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink():
        raise Problem("请使用普通下载目录。")
    v = rows[video][0] if video else None
    base = name_for(req.get("pattern"), info, v, req["mode"])
    if options["clip"]:
        base += " [" + "-".join(f"{t:g}" for t in options["clip"]) + "s]"
    uid = req.get("uid")
    folder = (
        checkpoint(root, uid)
        if uid
        else Path(tempfile.mkdtemp(prefix=".work-", dir=root))
    )
    folder.mkdir(exist_ok=True, mode=0o700)
    success = False
    try:
        inputs = {}
        lanes = min(8, max(1, int(req.get("lanes", 4))))
        sizes = [rows[k][0]["size"] or 0 for k in wanted]
        detail(
            title=info["title"][:160],
            quality=f"{v['w']} × {v['h']}" if v else ("附加文件" if assets else "音频"),
            total=sum(sizes),
        )

        def hook(d):
            check()
            if d["status"] == "downloading":
                report(
                    d.get("downloaded_bytes", 0),
                    d.get("total_bytes") or d.get("total_bytes_estimate"),
                    native_lanes,
                    None,
                    0,
                )

        if wanted:
            ydl.add_progress_hook(hook)
        for i, k in enumerate(wanted):
            check()
            item, f = rows[k]
            ext = item["ext"]
            if not re.fullmatch("[a-z0-9]{1,8}", ext or ""):
                raise Problem("媒体格式未知。")
            file = folder / f"{k}.{ext}"
            status = f"下载 {i + 1}/{len(wanted)} · " + (
                "画面" if item["video"] else "音轨"
            )
            tick = None
            speed = 0
            started = time.monotonic()

            def report(count, total, n, warning, attempt, i=i, status=status):
                nonlocal tick, speed
                if warning:
                    detail(
                        event=f"{status} · {warning} · 重试 {attempt}",
                        status="网络重试 · " + warning,
                        speed=0,
                        eta=None,
                    )
                    return
                now = time.monotonic()
                if tick is None and count and total and count >= transfer.CHUNK:
                    detail(event=f"{status} · 已恢复 {count / 1_000_000:.1f} MB")
                if tick and now - tick[0] < 0.45 and count != total:
                    return
                if total:
                    sizes[i] = total
                if tick and now > tick[0]:
                    rate = max(0, (count - tick[1]) / (now - tick[0]))
                    speed = speed * 0.6 + rate * 0.4 if speed else rate
                tick = (now, count)
                done = sum(sizes[:i]) + count
                entire = sum(sizes) if all(sizes) else 0
                detail(
                    status=status,
                    bytes=done,
                    total=entire,
                    speed=int(speed),
                    lanes=n,
                    value=min(1, done / entire) if entire else None,
                    eta=round(max(0, entire - done) / speed)
                    if entire and speed
                    else None,
                )

            original = item
            used = {k}
            active = k
            native_only = False
            refused = False
            renewals = 0
            available = rows
            if req["preset"] in ("smart", "hevc", "mp4") and not file.exists():
                # Reuse a completed fallback after an audio failure, or its last checkpoint.
                for alt, fmt in equivalent_sources(rows, original, used):
                    candidate = folder / f"{alt['key']}.{alt['ext']}"
                    if candidate.is_file() or (
                        not Path(str(file)+".json").exists() and Path(str(candidate)+".json").exists()
                    ):
                        active = alt["key"]
                        item, f, file = alt, fmt, candidate
                        used = {active}
                        break
            if not file.exists():
                for cycle in range(9):
                    check()
                    if file.is_file():
                        break
                    proto = f.get("protocol", "?")
                    detail(
                        status=status,
                        speed=0,
                        eta=None,
                        event=f"{status} · {proto} · {item['ext']} · {item['v'] if item['video'] else item['a']} · {lanes} 路上限",
                    )
                    try:
                        parallel = (
                            transfer.direct(f)
                            and (f.get("filesize") or item["size"] or 0) >= transfer.MIB
                        )
                        if parallel and not native_only:
                            try:
                                transfer.fetch(f, file, lanes, report, check)
                                break
                            except transfer.Unsupported as exc:
                                detail(event=f"{exc} · 改用原生下载")
                        native_lanes = (
                            lanes
                            if proto in ("m3u8_native", "http_dash_segments")
                            else 1
                        )
                        single = {
                            x: info[x]
                            for x in (
                                "id",
                                "title",
                                "duration",
                                "extractor",
                                "extractor_key",
                                "webpage_url",
                                "http_headers",
                            )
                            if x in info
                        }
                        ok, _ = ydl.dl(str(file), {**single, **f})
                        if not ok or not file.is_file():
                            raise transfer.Refresh("原生下载未完成")
                        break
                    except (
                        transfer.Refresh,
                        DownloadError,
                        TransportError,
                        HTTPError,
                    ) as exc:
                        check()
                        why = (
                            str(exc)
                            if isinstance(exc, transfer.Refresh)
                            else transfer.reason(exc)
                        )
                        partial = Path(str(file) + ".json").exists()
                        refused = refused or "403" in why
                        if "429" in why or cycle == 8:
                            raise Problem(f"{status} · {why}，请稍后重试。") from exc
                        backups = (
                            equivalent_sources(available, original, used)
                            if req["preset"] in ("smart", "hevc", "mp4") and refused
                            else []
                        )
                        # Give a partly downloaded representation priority over a new one.
                        switch = refused and renewals >= (4 if partial else 1) and backups and len(used) < 3
                        if not switch:
                            lanes = max(1, lanes // 2)
                            delay = min(16, 2 ** renewals)
                            detail(
                                status="重新解析并续传", speed=0, eta=None,
                                event=f"{status} · {why} · {delay} 秒后刷新链接 · {lanes} 路 · 重试 {cycle+1}/8",
                            )
                            wait_retry(delay)
                            if hasattr(ydl, "params"):
                                ydl.params["concurrent_fragment_downloads"] = lanes
                            _, available = read()
                            renewals += 1
                            if active in available:
                                item, f = available[active]
                                native_only = refused and not partial and renewals >= 4 and transfer.direct(f)
                                if native_only:
                                    detail(event="连续拒绝访问，尝试原生下载器")
                            else:
                                backups = (equivalent_sources(available, original, used)
                                           if req["preset"] in ("smart", "hevc", "mp4") else [])
                                if not backups:
                                    raise Problem("刷新后原规格暂不可用，已保留已有分段。") from exc
                                switch = True
                        if switch:
                            item, f = backups[0]
                            active = item["key"]
                            used.add(active)
                            file = folder / f"{active}.{item['ext']}"
                            sizes[i] = item["size"] or 0
                            native_only = refused = False
                            renewals = 0
                            detail(
                                status="切换同画质视频流",
                                event=f"{status} · {why}，切换至同分辨率 {item['v']}，独立续传",
                            )
                        tick = None
                        speed = 0
            check()
            try:
                item_meta = probe(file)
                expected = info.get("duration")
                if active != k and item_meta["video"]:
                    picture = item_meta["video"][0]
                    if (picture["width"], picture["height"]) != (
                        original["w"],
                        original["h"],
                    ):
                        raise Problem("备用流实际分辨率不一致，停止保存。")
                if (item["video"] and not item_meta["video"]) or (
                    item["audio"] and not item_meta["audio"]
                ):
                    raise Problem("下载流缺少预期轨道，请重试")
                if expected and abs(item_meta["duration"] - expected) > max(
                    1.25, min(8, expected * 0.01)
                ):
                    raise Problem("下载流时长异常，请重试")
                if (
                    f.get("filesize")
                    and transfer.direct(f)
                    and file.stat().st_size != f["filesize"]
                ):
                    raise Problem("源文件长度不符")
            except Problem:
                file.unlink(missing_ok=True)
                raise
            sizes[i] = file.stat().st_size
            detail(
                event=f"{status} · {sizes[i] / 1_000_000:.1f} MB · {time.monotonic() - started:.1f} 秒"
            )
            inputs[k] = (file, item)
        sidecars, subs = extras.resources(
            ydl, info, options, folder, base, check, emit, BIN + "ffmpeg"
        )
        tags = extras.tags(info, options, folder / "chapters.txt")
        completed = []
        for i, group in enumerate([audios] if video else [[k] for k in audios]):
            check()
            part = {
                k: inputs[k] for k in dict.fromkeys(([video] if video else []) + group)
            }
            f, label = render(
                part,
                (video, group),
                req["preset"],
                folder / f"result{i}",
                info.get("duration"),
                emit,
                check,
                clip=options["clip"],
                subtitles=subs,
                metadata=tags,
            )
            note = "" if video else " " + clean(rows[group[0]][0]["lang"])[:15]
            completed.append((f, label, base + note))
        check()
        completed.extend(sidecars)
        files = [publish(f, root, name) for f, _, name in completed]
        success = True
        return {
            "files": files,
            "method": "字幕与封面"
            if assets and len(sidecars) > 1 and options["cover"]
            else completed[0][1],
            "directory": str(root),
        }
    finally:
        if success or not uid:
            shutil.rmtree(folder, ignore_errors=True)


def attach_session(jar, records):
    # Memory-only, secure cookies confined to YouTube. Never create a cookie file.
    for c in records:
        domain, name, value = c["domain"], c["name"], c["value"]
        if domain not in (".youtube.com", "www.youtube.com", "youtube.com"):
            raise Problem("会话域名无效。")
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or re.search(
            r"[\x00-\x1F;\x7F]", value
        ):
            continue
        jar.set_cookie(
            http.cookiejar.Cookie(
                version=0,
                name=name,
                value=value,
                port=None,
                port_specified=False,
                domain=domain,
                domain_specified=domain.startswith("."),
                domain_initial_dot=domain.startswith("."),
                path="/",
                path_specified=True,
                secure=True,
                expires=None,
                discard=True,
                comment=None,
                comment_url=None,
                rest={},
            )
        )


def handle(req, emit):
    opts = {
        "logger": Quiet(),
        "quiet": True,
        "noprogress": True,
        "noplaylist": True,
        "writeautomaticsub": req.get("action") == "inspect"
        or bool((req.get("options") or {}).get("subs")),
        "socket_timeout": 45,
        "concurrent_fragment_downloads": min(8, max(1, int(req.get("lanes", 4)))),
        "retries": 5,
        "fragment_retries": 6,
        "skip_unavailable_fragments": False,
        "js_runtimes": {"node": {"path": NODE}},
        "ffmpeg_location": BIN,
        "allow_unplayable_formats": False,
        "cachedir": False,
        "fixup": "never",
    }
    if req.get("_detail"):
        opts["logger"].event = req["_detail"]
    try:
        with YoutubeDL(opts) as ydl:
            if req.get("session"):
                attach_session(ydl.cookiejar, req["session"])
                emit("已使用当前 YouTube 登录", None)
            return process(req, ydl, location(req.get("directory")), emit)
    except DownloadError as e:
        msg = str(e).lower()
        if "sign in" in msg or "confirm you" in msg:
            raise Problem(
                "YouTube 仍要求验证，请在网页上完成后重试。"
                if req.get("session")
                else "未检测到可用会话。请检查登录复用选项和 YouTube 登录状态。"
            ) from e
        if "video unavailable" in msg or "this video is unavailable" in msg:
            raise Problem("YouTube 返回视频不可用。") from e
        raise Problem("解析失败 · " + transfer.reason(e)) from e
