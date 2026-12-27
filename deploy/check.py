"""Asks a running dashboard for everything and compares the answers with this machine.

    sudo python3 deploy/check.py http://127.0.0.1:3050 [--commands uname,free,…] [--container NAME] [--files FOLDER]

The admin key comes from ADMIN_API_KEY or from /etc/vnav-pi-server.env.
--commands   exactly these have to be installed, and each has to work
--container  a container that prints "hello from inside". It is stopped and started again.
--files      the folder of the page "Files". It has to hold hello.txt and a link "outside" to /etc.
Without --container, Docker has to be out of reach.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

SETTINGS = "/etc/vnav-pi-server.env"


def own_key() -> str:
    if "ADMIN_API_KEY" in os.environ:
        return os.environ["ADMIN_API_KEY"]
    with open(SETTINGS, encoding="utf-8") as file:
        return re.search(r"^ADMIN_API_KEY=(.+)$", file.read(), re.M)[1]


class Dashboard:
    def __init__(self, address: str, key: str):
        self.address, self.key = address.rstrip("/"), key

    def ask(self, path: str, method: str = "GET", key: bool = True, body=None, headers=None) -> tuple[int, bytes]:
        data = None if body is None else json.dumps(body).encode()
        headers = {**({"X-API-Key": self.key} if key else {}), **({"Content-Type": "application/json"} if data else {}), **(headers or {})}
        try:
            with urllib.request.urlopen(urllib.request.Request(self.address + path, data, headers, method=method), timeout=40) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()
        except urllib.error.URLError:  # it is still starting
            return 0, b""

    def json(self, path: str, method: str = "GET", body=None):
        status, data = self.ask(path, method, body=body)
        assert status == 200, f"{method} {path}: {status} {data[:300]!r}"
        return json.loads(data)

    def live(self, count: int, origin: str) -> list[dict]:
        """The live connection, by hand, so that this script needs no packages."""
        place = urllib.parse.urlsplit(self.address)
        found = []
        with socket.create_connection((place.hostname, place.port), 20) as connection:
            connection.sendall((f"GET /ws/telemetry HTTP/1.1\r\nHost: {place.netloc}\r\nOrigin: {origin}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                                f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            stream = connection.makefile("rb")
            if b" 101 " not in stream.readline():
                return found
            while stream.readline() not in (b"\r\n", b""):
                pass
            while len(found) < count:
                kind, length = stream.read(2)
                length &= 127
                if length > 125:
                    length = int.from_bytes(stream.read(2 if length == 126 else 8), "big")
                data = stream.read(length)
                if kind & 15 == 1:
                    found.append(json.loads(data))
        return found


def output(*line: str) -> str:
    return subprocess.run(line, capture_output=True, text=True, check=True).stdout.strip()


def near(value: float, expected: float, share: float) -> bool:
    return abs(value - expected) <= share * expected


def wait_for(what: str, look, seconds: float = 30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := look():
            return found
        time.sleep(0.5)
    raise AssertionError(f"This did not happen in {seconds:.0f} seconds: {what}")


def check_values(board: Dashboard) -> str:
    now = board.json("/api/summary")
    with open("/proc/meminfo", encoding="ascii") as file:
        total = int(file.readline().split()[1]) * 1024
    with open("/proc/uptime", encoding="ascii") as file:
        uptime = float(file.read().split()[0])
    assert now["memory"]["total"] == total and 0 < now["memory"]["used"] < total, now["memory"]
    assert abs(now["uptime_seconds"] - uptime) < 30, (now["uptime_seconds"], uptime)
    assert now["kernel"] == platform.release() and now["architecture"] == platform.machine(), now
    assert len(now["cpu"]["cores"]) == os.cpu_count() and 0 <= now["cpu"]["percent"] <= 100, now["cpu"]
    assert now["name"] == os.environ.get("HOMELAB_HOSTNAME", socket.gethostname()), now["name"]

    card, address = re.search(r" dev (\S+) .*src (\S+)", output("ip", "-4", "route", "get", "192.0.2.1")).groups()
    assert now["network"]["local_ip"] == address, (now["network"]["local_ip"], address)
    seen = next(one for one in now["network"]["interfaces"] if one["name"] == card)
    with open(f"/sys/class/net/{card}/address", encoding="ascii") as file:
        assert seen["mac"] == file.read().strip() and seen["ip"] == address and seen["up"], seen

    root = next((disk for disk in now["disks"] if disk["mount"] == "/"), None)
    with open("/proc/mounts", encoding="utf-8") as file:
        layered = any(line.split()[1:3] == ["/", "overlay"] for line in file)  # this machine is itself a container
    if not layered:
        real = shutil.disk_usage("/")
        assert root and root["total"] == real.total and near(root["used"], real.used, 0.1), (root, real)
    return f"{now['os']}, {now['model']}, {len(now['cpu']['cores'])} cores, {total / 2**30:.1f} GB, {address} on {card}"


def check_live(board: Dashboard) -> str:
    first, second = board.live(2, board.address)
    assert second["time"] > first["time"] and second["network"]["download"] is not None
    assert board.live(1, "http://somewhere.else") == [], "another website may not listen"
    return f"every {second['time'] - first['time']:.1f} s"


def check_page(board: Dashboard) -> str:
    status, page = board.ask("/", key=False)
    parts = re.findall(r'(?:src|href)="\./([^"]+)"', page.decode())
    assert status == 200 and len(parts) >= 3, page[:500]
    for part in parts:
        assert board.ask(f"/{part}", key=False)[0] == 200, part
    return f"{len(parts)} files"


def check_lock(board: Dashboard) -> str:
    locked = [("GET", "/api/key"), ("GET", "/api/files"), ("POST", "/api/commands/uname"), ("PUT", "/api/settings"), ("PUT", "/api/services"),
              ("GET", "/api/services/found"), ("POST", "/api/containers/x/stop"), ("GET", "/api/containers/x/logs")]
    for method, path in locked:
        assert board.ask(path, method, key=False)[0] == 401, path
        assert board.ask(path, method, key=False, headers={"X-API-Key": "not-the-right-key"})[0] == 401, path
    assert board.ask("/api/key")[0] == 204
    return f"{len(locked)} addresses are closed without the key"


def check_commands(board: Dashboard, expected: set[str]) -> str:
    installed = {command["id"] for command in board.json("/api/commands") if command["installed"]}
    assert installed == expected, f"missing: {expected - installed}, more than expected: {installed - expected}"
    for name in sorted(installed):
        done = board.json(f"/api/commands/{name}", "POST")
        assert done["exit_code"] == 0 and done["output"] and not done["errors"], done
        print(f"     {done['line']}: {done['output'].splitlines()[0].strip()[:90]}")
    return f"{len(installed)} work"


def check_container(board: Dashboard, name: str) -> str:
    def state() -> str:
        return output("docker", "inspect", "--format", "{{.State.Status}}", name)

    def seen() -> dict | None:
        found = board.json("/api/containers")
        assert found["available"], found
        return next((one for one in found["containers"] if one["name"] == name), None)

    assert seen()["state"] == "running" == state()
    used = wait_for("load and memory of the container", lambda: (one := seen())["cpu_percent"] is not None and one["memory_used"] and one)
    assert "hello from inside" in board.ask(f"/api/containers/{name}/logs")[1].decode()
    board.json(f"/api/containers/{name}/stop", "POST")
    assert state() == "exited" and seen()["state"] == "exited"
    board.json(f"/api/containers/{name}/start", "POST")
    assert state() == "running" and seen()["state"] == "running"
    started = output("docker", "inspect", "--format", "{{.State.StartedAt}}", name)
    board.json(f"/api/containers/{name}/restart", "POST")
    assert state() == "running" and output("docker", "inspect", "--format", "{{.State.StartedAt}}", name) != started
    assert board.ask("/api/containers/no-such-container/stop", "POST")[0] == 404
    return f"{used['cpu_percent']} %, {used['memory_used'] / 2**20:.1f} MB, stopped, started and restarted"


def check_no_docker(board: Dashboard) -> str:
    found = board.json("/api/containers")
    assert not found["available"] and found["problem"], found
    return found["problem"]


def check_files(board: Dashboard, folder: str) -> str:
    listed = {item["name"]: item for item in board.json("/api/files")["items"]}
    assert set(listed) == set(os.listdir(folder)), listed
    assert listed["outside"]["kind"] == "locked"
    with open(os.path.join(folder, "hello.txt"), "rb") as file:
        content = file.read()
    for item in board.json("/api/files?path=folder")["items"]:
        assert board.ask(f"/api/files/download?path={item['path']}")[0] == 200, item
    assert board.json("/api/files/preview?path=hello.txt")["text"].encode() == content
    assert board.ask("/api/files/download?path=hello.txt") == (200, content)
    for path in ("outside/passwd", "../../etc/passwd", "/etc/passwd", "..%2f..%2fetc%2fpasswd"):
        status, data = board.ask(f"/api/files/download?path={path}")
        assert status in (403, 404) and b"root:" not in data, (path, status)
    return f"{len(listed)} entries, nothing outside of {folder}"


def check_settings(board: Dashboard) -> str:
    before = board.json("/api/settings")["sampling_interval"]
    board.json("/api/settings", "PUT", {"sampling_interval": 1})
    assert board.json("/api/settings")["sampling_interval"] == 1
    assert board.ask("/api/settings", "PUT", body={"sampling_interval": 0.01})[0] == 422
    board.json("/api/settings", "PUT", {"sampling_interval": before})
    return f"{before} s, 1 s and back"


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("address")
    options.add_argument("--commands")
    options.add_argument("--container")
    options.add_argument("--files")
    chosen = options.parse_args()
    board = Dashboard(chosen.address, own_key())
    wait_for("the first values", lambda: board.ask("/api/summary")[0] == 200)
    checks = {"values": lambda: check_values(board), "live": lambda: check_live(board), "page": lambda: check_page(board), "lock": lambda: check_lock(board)}
    if chosen.commands:
        checks["commands"] = lambda: check_commands(board, set(chosen.commands.split(",")))
    checks["containers"] = (lambda: check_container(board, chosen.container)) if chosen.container else (lambda: check_no_docker(board))
    if chosen.files:
        checks["files"] = lambda: check_files(board, chosen.files)
    checks["settings"] = lambda: check_settings(board)
    for name, check in checks.items():
        print(f"ok   {name}: {check()}", flush=True)


if __name__ == "__main__":
    main()
