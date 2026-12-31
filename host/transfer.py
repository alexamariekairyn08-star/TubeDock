"""Bounded HTTP Range downloads. Media links and credentials never enter checkpoints."""

import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests

MIB = 1024**2
CHUNK = 4 * MIB
TIMEOUT = (12, 45)
ATTEMPTS = 5


class Fault(Exception):
    pass


class Stop(Fault):
    pass


class Refresh(Fault):
    pass


class Unsupported(Fault):
    pass


def reason(exc):
    text = str(exc).lower()
    if "timed out" in text or "timeout" in text:
        return "网络读写超时"
    if "certificate" in text:
        return "TLS 证书验证失败"
    if "proxy" in text:
        return "代理连接失败"
    if "resolve" in text:
        return "DNS 解析失败"
    if "incomplete" in text or "broken" in text:
        return "连接中断，收到的数据不完整"
    if "reset" in text:
        return "连接被重置"
    code = re.search(r"(?:http(?: error)?[ :]+)([45]\d\d)", text)
    if code:
        return "HTTP " + code[1]
    return "连接异常 · " + type(exc).__name__


def direct(f):
    u = urlparse(f["url"])
    return (
        f.get("protocol", "https") in ("http", "https")
        and not f.get("fragments")
        and (
            (u.scheme == "https" and (u.hostname or "").endswith(".googlevideo.com"))
            or (u.scheme == "http" and u.hostname == "127.0.0.1")
        )
    )


class Ranges:
    def __init__(self, fmt, lanes, report, check):
        self.fmt = fmt
        self.lanes = max(1, min(int(lanes), 8))
        self.report = report
        self.check = check
        self.sessions = threading.local()
        self.lock = threading.RLock()
        self.halt = threading.Event()
        self.retries = 0
        self.fail = None
        self.opened = []
        self.identity = None

    def close(self):
        for s in self.opened:
            s.close()

    def response(self, a, b):
        if not hasattr(self.sessions, "http"):
            self.sessions.http = requests.Session()
            self.opened.append(self.sessions.http)
        headers = {
            k: v
            for k, v in self.fmt.get("http_headers", {}).items()
            if k.lower()
            in {"user-agent", "accept", "accept-language", "referer", "origin"}
        }
        headers.update({"Accept-Encoding": "identity", "Range": f"bytes={a}-{b}"})
        r = self.sessions.http.get(
            self.fmt["url"], headers=headers, stream=True, timeout=TIMEOUT
        )
        try:
            status = r.status_code
            if status in (401, 403, 410, 416):
                raise Refresh(f"HTTP {status}，媒体地址失效或拒绝访问")
            if status == 429:
                raise Fault("HTTP 429 · 服务端限制请求频率，请稍后降低并发重试")
            if status == 200:
                raise Unsupported("服务器不支持分段")
            if status in (408, 425) or 500 <= status < 600:
                raise requests.ConnectionError(f"HTTP {status}")
            if status != 206:
                raise Fault(f"下载 HTTP {status}")
            match = re.fullmatch(
                r"bytes (\d+)-(\d+)/(\d+)",
                r.headers.get("Content-Range", ""),
                re.IGNORECASE,
            )
            if not match:
                raise Unsupported("没有有效 Content-Range")
            start, end, total = map(int, match.groups())
            if (
                (start, end) != (a, min(b, total - 1))
                or total <= 0
                or r.headers.get("Content-Encoding", "identity") != "identity"
            ):
                raise Unsupported("分段位置与请求不一致")
            ident = [total, r.headers.get("ETag"), r.headers.get("Last-Modified")]
            if self.identity and self.identity != ident:
                raise Refresh("远端文件版本变更")
            self.identity = ident
            return r
        except BaseException:
            r.close()
            raise

    def retry(self, fn):
        for attempt in range(ATTEMPTS):
            self.check()
            if self.halt.is_set():
                raise Stop("已停止")
            try:
                return fn()
            except requests.RequestException as exc:
                if isinstance(exc, requests.exceptions.SSLError) and "certificate" in str(exc).lower():
                    raise Fault(reason(exc)) from exc
                if attempt + 1 == ATTEMPTS:
                    raise Refresh(reason(exc)) from exc
                with self.lock:
                    self.retries += 1
                    self.report(None, None, self.lanes, reason(exc), self.retries)
                for _ in range(min(80, 5 * 2**attempt)):
                    self.check()
                    if self.halt.wait(0.1):
                        raise Stop("已停止")

    def probe(self):
        def read():
            with self.response(0, 65535) as r:
                block = r.content
                if len(block) != min(self.identity[0], 65536):
                    raise requests.ConnectionError("incomplete probe")
                return hashlib.sha256(block).hexdigest()

        return self.retry(read)

    def run(self, path, limit=None):
        prefix = self.probe()
        total = min(limit or self.identity[0], self.identity[0])
        if self.fmt.get("filesize") and self.identity[0] != self.fmt["filesize"]:
            raise Refresh("响应长度与媒体清单不符")
        fingerprint = [*self.identity, prefix, total, CHUNK]
        partial = Path(str(path) + ".ranges")
        ledger = Path(str(path) + ".json")
        starts = list(range(0, total, CHUNK))
        done, blocks = set(), {}
        if partial.exists() and ledger.exists() and partial.stat().st_size == total:
            try:
                old = json.loads(ledger.read_text())
                if old["identity"] == fingerprint:
                    with partial.open("rb") as src:
                        for start in starts:
                            self.check()
                            record = old.get("blocks", {}).get(str(start))
                            if not record:
                                continue
                            size, digest = record
                            if type(size) is not int or not 0 < size <= min(CHUNK, total-start):
                                continue
                            src.seek(start)
                            if hashlib.sha256(src.read(size)).hexdigest() == digest:
                                blocks[start] = record
                                if size == min(CHUNK, total-start):
                                    done.add(start)
            except (KeyError, ValueError, TypeError, AttributeError):
                done.clear()
                blocks.clear()
        pending = [i for i in starts if i not in done]
        self.lanes = min(self.lanes, max(1, len(pending)))
        current = sum(size for size, _ in blocks.values())
        self.report(current, total, self.lanes, None, self.retries)
        fd = os.open(partial, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if not blocks:
                ledger.unlink(missing_ok=True)
                os.ftruncate(fd, 0)
                os.ftruncate(fd, total)

            def part(start):
                nonlocal current
                end = min(total, start + CHUNK) - 1
                cursor = start + blocks.get(start, (0,))[0]

                def receive():
                    nonlocal cursor, current
                    with self.response(cursor, end) as r:
                        for data in r.iter_content(128 * 1024):
                            self.check()
                            if self.halt.is_set():
                                raise Stop("已停止")
                            if cursor + len(data) > end + 1:
                                raise Unsupported("分段超出范围")
                            if os.pwrite(fd, data, cursor) != len(data):
                                raise Fault("磁盘写入不完整")
                            cursor += len(data)
                            with self.lock:
                                current += len(data)
                                self.report(
                                    current, total, self.lanes, None, self.retries
                                )
                        if cursor != end + 1:
                            raise requests.ConnectionError("incomplete response")

                try:
                    self.retry(receive)
                finally:
                    # A stopped lane can still contribute a verified prefix.
                    if cursor > start:
                        with self.lock:
                            os.fsync(fd)
                            size = cursor - start
                            data = os.pread(fd, size, start)
                            if len(data) != size:
                                raise Fault("磁盘分段读取不完整")
                            blocks[start] = [size, hashlib.sha256(data).hexdigest()]
                            if cursor == end + 1:
                                done.add(start)
                            tmp = ledger.with_suffix(".new")
                            tmp.write_text(json.dumps({
                                "identity": fingerprint, "done": sorted(done), "blocks": blocks
                            }))
                            tmp.replace(ledger)

            def worker():
                try:
                    while True:
                        with self.lock:
                            if self.halt.is_set() or not pending:
                                return
                            index = pending.pop(0)
                        part(index)
                except BaseException as exc:  # noqa: BLE001 - propagate the first worker error after joining
                    with self.lock:
                        if not self.fail:
                            self.fail = exc
                        self.halt.set()

            with ThreadPoolExecutor(max_workers=self.lanes) as pool:
                list(pool.map(lambda _: worker(), range(self.lanes)))
            if self.fail:
                raise self.fail
            if len(done) != len(starts) or current != total:
                raise Fault("分段校验未通过")
        finally:
            os.close(fd)
        partial.replace(path)
        ledger.unlink(missing_ok=True)


def fetch(fmt, path, lanes, report, check, limit=None):
    session = Ranges(fmt, lanes, report, check)
    try:
        session.run(path, limit)
    finally:
        session.close()


def benchmark(fmt, folder, check, emit):
    if not direct(fmt):
        raise Fault("测速需要支持 Range 的直连视频流")
    results = []
    expected = None
    for count in [1, 4]:
        emit(f"正在测试 {count} 路 · 同一视频前 24 MB", None)
        path = folder / f"speed{count}"
        t = time.monotonic()
        fetch(fmt, path, count, lambda *a: None, check, 24_000_000)
        duration = time.monotonic() - t
        digest = hashlib.sha256(path.read_bytes()).digest()
        if expected and digest != expected:
            raise Fault("测速数据不一致")
        expected = digest
        results.append(round(path.stat().st_size / 1_000_000 / duration, 2))
    return results
