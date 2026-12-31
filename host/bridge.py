import json
import os
import shutil
import struct
import subprocess
import sys
import threading


def send(value):
    data = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
    if len(data) > 1024 * 1024:
        raise ValueError("oversized message")
    output.write(struct.pack("<I", len(data)) + data)
    output.flush()


def read(n):
    data = bytearray()
    while len(data) < n:
        part = os.read(0, n - len(data))
        if not part:
            raise EOFError
        data.extend(part)
    return data


def message():
    size = struct.unpack("<I", read(4))[0]
    if not 0 < size <= 65536:
        raise ValueError
    return json.loads(read(size))


def main():
    if (
        len(sys.argv) < 2
        or sys.argv[1] != "chrome-extension://bplbmoahcjakhbcefnaekpmcgllnpoek/"
    ):
        return
    req = message()
    import transfer
    from engine import Problem, checkpoint, handle, location

    control = []

    def listen():
        try:
            m = message()
            control.append("cancel" if m.get("action") == "cancel" else "pause")
        except (EOFError, ValueError, OSError):
            control.append("pause")

    def check():
        if control:
            raise transfer.Stop(control[0])

    def emit(status, value):
        check()
        send({"status": status, "value": value, "speed": 0, "eta": None})

    emit.controlled = True

    def cleanup():
        p = checkpoint(location(req.get("directory")), req["uid"])
        if p.exists():
            shutil.rmtree(p)

    try:
        action = req.get("action")
        if action in ("engineInfo", "engineUpdate", "engineReset"):
            import maintenance

            result = maintenance.manage(action)
        elif action == "discard":
            cleanup()
            result = {}
        elif action == "reveal":
            path = location(req.get("directory"))
            path.mkdir(exist_ok=True, parents=True)
            name = req.get("file", "")
            if (
                name
                and "/" not in name
                and not name.startswith(".")
                and (path / name).is_file()
            ):
                subprocess.run(["/usr/bin/open", "-R", str(path / name)], check=True)
            else:
                subprocess.run(["/usr/bin/open", str(path)], check=True)
            result = {}
        elif action == "validate":
            result = {"directory": str(location(req.get("directory")))}
        else:
            if req.get("uid"):
                threading.Thread(target=listen, daemon=True).start()
            req["_check"] = check
            req["_detail"] = lambda **m: send(m)
            result = handle(req, emit)
        send({"done": True, "result": result})
    except (Problem, transfer.Fault) as e:
        send({"done": True, "error": str(e)})
    except PermissionError:
        send({"done": True, "error": "Mac 拒绝访问，请检查目录权限。"})
    except OSError as e:
        send(
            {
                "done": True,
                "error": "磁盘空间不足"
                if e.errno == 28
                else f"本机读写失败（{e.errno}）",
            }
        )
    except Exception as e:  # noqa: BLE001
        send({"done": True, "error": "处理失败 · " + transfer.reason(e)})


if __name__ == "__main__":
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    main()
