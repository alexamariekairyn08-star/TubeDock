"""Local-only >4GiB transfer with abrupt native host exit and HTTP resume."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path("host").resolve()))
import transfer as t

SIZE = 4096 * t.MIB + 1577
seen = []
block = bytes(range(256)) * 4096


def chunk(start):
    # Unique for each MiB, including offsets beyond 32 bits.
    data = start.to_bytes(8, "little") + block[8:]
    return data[: min(t.MIB, SIZE - start)]


class Source(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        a, b = map(int, re.findall(r"\d+", self.headers["Range"]))
        seen.append((a, b))
        self.send_response(206)
        self.send_header("Content-Range", f"bytes {a}-{b}/{SIZE}")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        for start in range(a, b + 1, t.MIB):
            self.wfile.write(chunk(start)[: b + 1 - start])


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def interrupted(n, *args):
    if n and n > SIZE // 2:
        os._exit(22)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        t.fetch({"url": sys.argv[1]}, Path(sys.argv[2]), 4, interrupted, lambda: None)
        raise AssertionError("expected interruption")
    with tempfile.TemporaryDirectory() as tmp, Server(("127.0.0.1", 0), Source) as http:
        threading.Thread(target=http.serve_forever, daemon=True).start()
        path = Path(tmp) / "stream"
        url = f"http://127.0.0.1:{http.server_port}/sample"
        result = subprocess.run([sys.executable, __file__, url, str(path)], check=False)
        assert result.returncode == 22 and not path.exists()
        done = set(json.loads(path.with_suffix(".json").read_text())["done"])
        assert len(done) > 490
        print("Interrupted at", len(done), "complete chunks", flush=True)
        seen.clear()
        t.fetch({"url": url}, path, 4, lambda *a: None, lambda: None)
        assert not done.intersection(a for a, b in seen if b > 65535)
        assert path.stat().st_size == SIZE
        digest = hashlib.sha256()
        for k in range(0, SIZE, t.MIB):
            digest.update(chunk(k))
        with path.open("rb") as f:
            assert hashlib.file_digest(f, "sha256").digest() == digest.digest()
        http.shutdown()
        print(
            "PASS resumed from disk, no repeated completed ranges,",
            SIZE,
            "bytes, SHA256 identical",
        )
