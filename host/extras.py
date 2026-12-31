"""YouTube-only side assets, timeline conversion and playlist enumeration."""

import html
import math
import re
import subprocess
from urllib.parse import urlsplit

from transfer import Fault
from yt_dlp.networking.exceptions import RequestError

VID = re.compile(r"[\w-]{11}", re.ASCII)
LIST = re.compile(r"[\w-]{2,128}", re.ASCII)
PAGE = 50


def playlist(req, ydl):
    key = req.get("list", "")
    page = req.get("page", 1)
    if not LIST.fullmatch(key) or type(page) is not int or not 1 <= page <= 10000:
        raise Fault("无效的播放列表或页码。")
    start = (page - 1) * PAGE + 1
    ydl.params.update(
        noplaylist=False,
        extract_flat="in_playlist",
        ignoreerrors=True,
        playliststart=start,
        playlistend=start + PAGE,
        lazy_playlist=True,
    )
    info = ydl.extract_info(
        "https://www.youtube.com/playlist?list=" + key, download=False
    )
    if not info:
        raise Fault("播放列表不可用，请检查访问权限。")
    entries = list(info.get("entries") or [])
    items = []
    for i, e in enumerate(entries[:PAGE], start):
        if (
            not e
            or not VID.fullmatch(e.get("id") or "")
            or e.get("live_status") in ("is_live", "is_upcoming")
        ):
            continue
        items.append(
            {"id": e["id"], "title": (e.get("title") or e["id"])[:180], "index": i}
        )
    return {
        "title": (info.get("title") or "播放列表")[:180],
        "items": items,
        "more": len(entries) > PAGE,
        "page": page,
    }


def allowed(url, cover=False):
    u = urlsplit(url or "")
    hosts = (
        ("ytimg.com", "ggpht.com", "googleusercontent.com")
        if cover
        else ("youtube.com", "googlevideo.com")
    )
    return (
        u.scheme == "https"
        and u.hostname
        and any(u.hostname == h or u.hostname.endswith("." + h) for h in hosts)
    )


def captions(info):
    tracks = {}
    for field, kind in [("subtitles", "manual"), ("automatic_captions", "auto")]:
        for lang, formats in (info.get(field) or {}).items():
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,45}", lang) or lang == "live_chat":
                continue
            f = next(
                (x for x in formats if x.get("ext") == "vtt" and allowed(x.get("url"))),
                None,
            )
            if f:
                key = kind + "." + lang
                tracks[key] = (
                    {
                        "key": key,
                        "lang": lang,
                        "name": (f.get("name") or lang)[:90],
                        "auto": kind == "auto",
                    },
                    f["url"],
                )
    return tracks


def covers(info):
    choices = [
        x["url"]
        for x in reversed(info.get("thumbnails") or [])
        if allowed(x.get("url"), True)
    ]
    if allowed(info.get("thumbnail"), True):
        choices.append(info["thumbnail"])
    return list(dict.fromkeys(choices))


def inspect(info):
    return {
        "captions": [x[0] for x in captions(info).values()],
        "cover": bool(covers(info)),
        "chapters": [
            {
                "start": c.get("start_time", 0),
                "end": c.get("end_time"),
                "title": str(c.get("title") or "")[:120],
            }
            for c in (info.get("chapters") or [])[:500]
        ],
    }


def options(req, info):
    o = req.get("options") or {}
    if not isinstance(o, dict):
        raise Fault("附加选项无效。")
    mode = req.get("mode")
    assets = mode == "assets"
    video = mode in ("full", "video")
    keys = o.get("subs", [])
    if (
        not isinstance(keys, list)
        or len(keys) > 20
        or not all(isinstance(k, str) and k in captions(info) for k in keys)
    ):
        raise Fault("字幕已变更或选择超过 20 条，请重新选择。")
    embed = bool(keys and video and o.get("embed"))
    if assets and not (keys or o.get("cover")):
        raise Fault("请先选择封面或字幕。")
    clip = o.get("clip")
    if clip is not None:
        if (
            not isinstance(clip, list)
            or len(clip) != 2
            or not all(type(x) in (float, int) and math.isfinite(x) for x in clip)
        ):
            raise Fault("截取时间无效。")
        a, b = clip
        if not (0 <= a < b <= float(info.get("duration") or 0) + 0.05 and b - a >= 0.1):
            raise Fault("截取区间超出时长或少于 0.1 秒。")
        if video and req["preset"] in ("auto", "mkv"):
            raise Fault("精确截取请选择智能 MP4、H.264、HEVC 或 WebM。")
    return {
        "clip": clip,
        "subs": list(dict.fromkeys(keys)),
        "cover": bool(o.get("cover")),
        "embed": embed,
        "separate": not embed or bool(o.get("separate")),
        "metadata": video and bool(o.get("metadata", req.get("preset") == "smart")),
        "chapters": video and bool(o.get("chapters", req.get("preset") == "smart")),
    }


def read_asset(ydl, url, check, cover=False):
    with ydl.urlopen(url) as r:
        if not allowed(r.url, cover):
            raise Fault("资源地址不受支持。")
        data = bytearray()
        while True:
            check()
            block = r.read(131072)
            if not block:
                break
            data.extend(block)
            if len(data) > 24 * 1024**2:
                raise Fault("附加文件过大。")
        return bytes(data)


def timestamp(ms):
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    )


def clock(s):
    n = 0
    for part in s.replace(",", ".").split(":"):
        n = n * 60 + float(part)
    return round(n * 1000)


def intersect(a, b, clip):
    if clip:
        start, end = [round(x * 1000) for x in clip]
        return max(0, a - start), min(b, end) - start
    return a, b


def srt(data, clip):
    raw = (
        data.decode("utf-8-sig", errors="replace").replace("\r", "").replace("\x00", "")
    )
    if not raw.startswith("WEBVTT"):
        raise Fault("未收到有效的 WebVTT 字幕。")
    cues = []
    stamp = r"((?:\d+:)?\d{2}:\d{2}[.,]\d{3})"
    for block in re.split(r"\n[ \t]*\n", raw):
        m = re.search(
            "^" + stamp + r"\s+-->\s+" + stamp + r"[^\n]*\n", block, re.MULTILINE
        )
        if not m:
            continue
        a, b = intersect(clock(m[1]), clock(m[2]), clip)
        if b <= a:
            continue
        line = html.unescape(re.sub(r"<[^>]*>", "", block[m.end() :])).strip()
        if not line:
            continue
        if cues and cues[-1][2] == line and a <= cues[-1][1] + 30:
            cues[-1][1] = max(b, cues[-1][1])
        else:
            cues.append([a, b, line])
    if not cues:
        raise Fault("该时段没有有效字幕，请调整截取范围或字幕语言。")
    return "".join(
        f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{line}\n\n"
        for i, (a, b, line) in enumerate(cues, 1)
    )


def resources(ydl, info, o, folder, base, check, emit, ffmpeg):
    files = []
    embedded = []
    source = captions(info)
    for i, key in enumerate(o["subs"]):
        check()
        track, url = source[key]
        emit(f"正在读取字幕 {i + 1}/{len(o['subs'])} · {track['lang']}", None)
        try:
            data = read_asset(ydl, url, check)
        except Fault:
            raise
        except Exception as exc:
            raise Fault("字幕请求失败，请稍后重试或减少所选语言。") from exc
        file = folder / f"sub{i}.srt"
        file.write_text(srt(data, o["clip"]), encoding="utf-8")
        if o["separate"]:
            files.append((file, "字幕", base + "." + key))
        if o["embed"]:
            embedded.append((file, track))
    if o["cover"]:
        emit("正在保存封面", None)
        image = folder / "cover.jpg"
        for url in covers(info)[:6]:
            check()
            try:
                data = read_asset(ydl, url, check, True)
                if not data.startswith((b"\xff\xd8\xff", b"RIFF", b"\x89PNG")):
                    continue
                result = subprocess.run(
                    [
                        ffmpeg,
                        "-v",
                        "error",
                        "-y",
                        "-protocol_whitelist",
                        "pipe",
                        "-f",
                        "image2pipe",
                        "-i",
                        "pipe:0",
                        "-frames:v",
                        "1",
                        "-q:v",
                        "2",
                        str(image),
                    ],
                    input=data,
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if not result.returncode and image.is_file() and image.stat().st_size:
                    files.append((image, "封面", base + ".cover"))
                    break
            except Fault:
                raise
            except (RequestError, OSError, subprocess.TimeoutExpired):
                emit("正在尝试其他封面尺寸", None)
        else:
            raise Fault("无法获取封面，请稍后重试或取消封面选项。")
    return files, embedded


def tags(info, o, path):
    lines = [";FFMETADATA1"]

    def add(key, val):
        value = " ".join(str(val or "").split())[:4000]
        if value:
            lines.append(key + "=" + re.sub(r"([\\=;#])", r"\\\1", value))

    if o["metadata"]:
        add("title", info.get("title"))
        add("artist", info.get("channel") or info.get("uploader"))
        add("date", info.get("upload_date"))
        add("description", info.get("description"))
        add("comment", "https://www.youtube.com/watch?v=" + info["id"])
    if o["chapters"]:
        for c in info.get("chapters") or []:
            a, b = intersect(
                round(1000 * (c.get("start_time") or 0)),
                round(1000 * (c.get("end_time") or info.get("duration") or 0)),
                o["clip"],
            )
            if b <= a:
                continue
            lines.extend(["[CHAPTER]", "TIMEBASE=1/1000", f"START={a}", f"END={b}"])
            add("title", c.get("title"))
    if len(lines) > 1:
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path
    return None
