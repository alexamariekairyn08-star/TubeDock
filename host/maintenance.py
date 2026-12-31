"""User-initiated, isolated stable yt-dlp updates with a bundled fallback."""

import fcntl
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from transfer import Fault
from yt_dlp.version import __version__

BASE = Path(__file__).resolve().parents[1]
LINK = BASE / "current-engine"
UV = "/opt/homebrew/bin/uv"


def info():
    return {"version": __version__, "custom": LINK.is_symlink()}


def manage(action):
    if action == "engineInfo":
        return info()
    if action not in ("engineUpdate", "engineReset"):
        raise Fault("未知维护操作。")
    with (BASE / "update.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Fault("引擎正在更新，请稍后重试。") from exc
        if action == "engineReset":
            if LINK.is_symlink():
                LINK.unlink()
            return {}
        path = Path(tempfile.mkdtemp(prefix="engine-", dir=BASE))
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            in {
                "PATH",
                "HOME",
                "TMPDIR",
                "LANG",
                "HTTPS_PROXY",
                "HTTP_PROXY",
                "NO_PROXY",
            }
        }

        def run(*cmd):
            return subprocess.run(
                cmd,
                cwd=BASE,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=180,
                check=True,
            ).stdout.strip()

        try:
            python = str(path / "bin/python")
            run(
                UV,
                "--no-config",
                "venv",
                "--no-python-downloads",
                "--python",
                str(BASE / "venv/bin/python"),
                str(path),
            )
            run(
                UV,
                "--no-config",
                "pip",
                "install",
                "--python",
                python,
                "--only-binary",
                ":all:",
                "--default-index",
                "https://pypi.org/simple",
                "--prerelease",
                "disallow",
                "--refresh-package",
                "yt-dlp",
                f"yt-dlp[default]>={__version__}",
                "requests>=2.32",
            )
            version = run(
                python,
                "-Es",
                "-c",
                "import sys; sys.path.insert(0,'host'); import engine, yt_dlp.version, yt_dlp_ejs; print(yt_dlp.version.__version__)",
            )
            if version == __version__:
                return info()
            staged = path / "activate"
            staged.symlink_to(path.name)
            staged.replace(LINK)
            return {"version": version, "custom": True}
        except (subprocess.SubprocessError, OSError) as exc:
            raise Fault("更新失败，原引擎仍可用。请检查网络、PyPI 和 uv。") from exc
        finally:
            if LINK.resolve() != path:
                shutil.rmtree(path, ignore_errors=True)
