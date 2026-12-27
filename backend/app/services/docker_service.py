"""Talks to Docker itself, over its socket, with nothing but the standard library."""
from __future__ import annotations

import http.client
import json
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from app.schemas.telemetry import Container

ACTIONS = {"start": "started", "stop": "stopped", "restart": "restarted"}
STATS_FOR = 4.0  # seconds that a measurement is kept


class DockerError(Exception):
    """Docker is missing, forbidden, or said no. The text can be shown to people."""


class UnknownContainer(DockerError):
    pass


class _SocketConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float):
        super().__init__("docker", timeout=timeout)
        self._path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._path)


def split_stream(data: bytes) -> bytes:
    """Output and errors arrive in blocks, each behind a header of 8 bytes."""
    parts, at = [], 0
    while at + 8 <= len(data):
        size = int.from_bytes(data[at + 4:at + 8], "big")
        parts.append(data[at + 8:at + 8 + size])
        at += 8 + size
    return b"".join(parts)


def port_names(ports: list[dict]) -> list[str]:
    names = []
    for port in sorted(ports, key=lambda p: (p["PrivatePort"], p.get("PublicPort", 0))):
        inside = f"{port['PrivatePort']}/{port['Type']}"
        name = f"{port['PublicPort']} → {inside}" if port.get("PublicPort") else inside
        if name not in names:  # the same port is listed for IPv4 and IPv6
            names.append(name)
    return names


def memory_used(stats: dict) -> tuple[int | None, int | None]:
    """Without the file cache, like `docker stats`. Raspberry Pi OS does not count memory unless it is told to."""
    memory = stats.get("memory_stats") or {}
    used = memory.get("usage")
    if used is None:
        return None, None
    details = memory.get("stats") or {}
    cache = details.get("inactive_file", details.get("total_inactive_file", 0))
    return used - cache if cache < used else used, memory.get("limit")


class Docker:
    def __init__(self, address: str):
        self._address = address
        self._cpu_before: dict[str, tuple[int, int]] = {}
        self._stats: tuple[float, dict[str, dict]] = (-STATS_FOR, {})

    def _connect(self, timeout: float) -> http.client.HTTPConnection:
        parts = urlsplit(self._address)
        if parts.scheme == "unix":
            if not hasattr(socket, "AF_UNIX"):
                raise DockerError("Docker cannot be reached on this system. Set DOCKER_HOST to tcp://address:port.")
            return _SocketConnection(parts.path, timeout)
        if parts.scheme in ("tcp", "http") and parts.hostname:
            return http.client.HTTPConnection(parts.hostname, parts.port or 2375, timeout=timeout)
        raise DockerError("DOCKER_HOST must start with unix:// or tcp://.")

    def _ask(self, method: str, path: str, timeout: float = 5.0) -> bytes:
        connection = self._connect(timeout)
        try:
            connection.request(method, path)
            answer = connection.getresponse()
            body = answer.read()
        except FileNotFoundError:
            raise DockerError("Docker is not installed or not running.") from None
        except PermissionError:
            raise DockerError("This service may not use Docker. Add its user to the group docker.") from None
        except (OSError, http.client.HTTPException) as error:
            raise DockerError(f"Docker does not answer: {error or type(error).__name__}") from None
        finally:
            connection.close()
        if answer.status >= 400:
            try:
                reason = json.loads(body)["message"]
            except (ValueError, KeyError, TypeError):
                reason = f"error {answer.status}"
            raise DockerError(f"Docker said: {reason}")
        return body

    def _list(self) -> list[dict]:
        return json.loads(self._ask("GET", "/containers/json?all=1"))

    def containers(self, with_stats: bool = False) -> list[Container]:
        raw = self._list()
        stats = self._measure([item["Id"] for item in raw if item["State"] == "running"]) if with_stats else {}
        found = [Container(
            id=item["Id"][:12],
            name=(item.get("Names") or [item["Id"][:12]])[0].lstrip("/"),
            image=item["Image"], state=item["State"], status=item["Status"], created=item["Created"],
            ports=port_names(item.get("Ports") or []),
            **stats.get(item["Id"], {}),
        ) for item in raw]
        return sorted(found, key=lambda container: (container.state != "running", container.name.lower()))

    def _measure(self, ids: list[str]) -> dict[str, dict]:
        taken, known = self._stats
        if time.monotonic() - taken < STATS_FOR and set(ids) <= set(known):
            return known

        def one(container: str) -> dict:
            try:
                stats = json.loads(self._ask("GET", f"/containers/{container}/stats?stream=false&one-shot=true"))
            except (DockerError, ValueError):  # it may have stopped just now
                return {}
            used, limit = memory_used(stats)
            return {"cpu_percent": self._cpu(container, stats.get("cpu_stats") or {}), "memory_used": used, "memory_limit": limit}

        with ThreadPoolExecutor(4) as pool:
            found = dict(zip(ids, pool.map(one, ids)))
        self._cpu_before = {container: value for container, value in self._cpu_before.items() if container in found}
        self._stats = (time.monotonic(), found)
        return found

    def _cpu(self, container: str, cpu: dict) -> float | None:
        """100 % is one full core, like in `docker stats`. It takes two measurements to know it."""
        used, system = (cpu.get("cpu_usage") or {}).get("total_usage"), cpu.get("system_cpu_usage")
        if used is None or system is None:
            return None
        before = self._cpu_before.get(container)
        self._cpu_before[container] = (used, system)
        if before is None or system <= before[1] or used < before[0]:
            return None
        return round(100 * (used - before[0]) / (system - before[1]) * (cpu.get("online_cpus") or 1), 1)

    def _find(self, wanted: str) -> tuple[str, str]:
        """Only what Docker has listed is ever put into an address."""
        for item in self._list():
            name = (item.get("Names") or [""])[0].lstrip("/")
            if wanted in (item["Id"], item["Id"][:12], name):
                return item["Id"], name or item["Id"][:12]
        raise UnknownContainer("There is no such container.")

    def act(self, wanted: str, action: str) -> str:
        container, name = self._find(wanted)
        wait = "" if action == "start" else "?t=10"
        self._ask("POST", f"/containers/{container}/{action}{wait}", timeout=30)
        self._stats = (-STATS_FOR, {})
        return f"{name} was {ACTIONS[action]}"

    def logs(self, wanted: str, lines: int) -> str:
        container, _ = self._find(wanted)
        plain = json.loads(self._ask("GET", f"/containers/{container}/json"))["Config"]["Tty"]
        data = self._ask("GET", f"/containers/{container}/logs?stdout=1&stderr=1&timestamps=1&tail={int(lines)}", timeout=15)
        return (data if plain else split_stream(data)).decode("utf-8", errors="replace")
