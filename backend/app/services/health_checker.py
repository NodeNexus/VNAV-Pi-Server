"""The programs to watch: the list, whether they answer, and which known ones run here."""
from __future__ import annotations

import http.client
import socket
import ssl
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from pydantic import TypeAdapter, ValidationError

from app import __version__
from app.core.store import JsonFile
from app.schemas.telemetry import Service, ServiceEntry

ENTRIES = TypeAdapter(list[ServiceEntry])
AGENT = {"User-Agent": f"vnavhomelab/{__version__}"}
MOST = 60


def unchecked_tls() -> ssl.SSLContext:
    """Programs at home mostly use certificates they made themselves. Only the answer counts here."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def ask_web(host: str, port: int, path: str, tls: bool, timeout: float) -> tuple[int, dict[str, str], bytes]:
    connection = (http.client.HTTPSConnection(host, port, timeout=timeout, context=unchecked_tls()) if tls
                  else http.client.HTTPConnection(host, port, timeout=timeout))
    try:
        connection.request("GET", path, headers=AGENT)
        answer = connection.getresponse()
        return answer.status, dict(answer.getheaders()), answer.read(20_000)
    finally:
        connection.close()


def check(entry: ServiceEntry, timeout: float = 2.0) -> Service:
    started = time.perf_counter()
    try:
        if entry.check == "tcp":
            socket.create_connection((entry.host, entry.port), timeout).close()
            status = "running"
        else:
            code = ask_web(entry.host, entry.port, entry.path, entry.check == "https", timeout)[0]
            status = "running" if code < 500 else "unhealthy"  # "please log in" is a good answer too
        took = round((time.perf_counter() - started) * 1000, 1)
    except (OSError, http.client.HTTPException):
        status, took = "stopped", None
    return Service(**entry.model_dump(), status=status, response_ms=took, checked=time.time())


@dataclass(frozen=True)
class Known:
    """A program that can be recognised by its answer, so that a port alone never decides."""
    id: str
    name: str
    category: str
    description: str
    ports: tuple[int, ...]
    sign: bytes
    path: str | None = None  # None: `say` is sent over plain TCP
    say: bytes = b""

    def entry(self, port: int) -> ServiceEntry:
        web = self.path is not None
        return ServiceEntry(id=self.id, name=self.name, category=self.category, description=self.description, port=port,
                            check="http" if web else "tcp", path=self.path or "/", link="auto" if web else "none")


KNOWN = (
    Known("portainer", "Portainer", "Containers", "Manages Docker in the browser", (9000,), b"InstanceID", "/api/status"),
    Known("grafana", "Grafana", "Monitoring", "Charts and dashboards", (3000, 3001), b'"database"', "/api/health"),
    Known("prometheus", "Prometheus", "Monitoring", "Collects measurements over time", (9090,), b"Prometheus", "/-/healthy"),
    Known("uptime-kuma", "Uptime Kuma", "Monitoring", "Watches websites and services", (3001, 3002), b"Uptime Kuma", "/dashboard"),
    Known("node-red", "Node-RED", "Automation", "Connects devices with flows", (1880,), b"Node-RED", "/"),
    Known("home-assistant", "Home Assistant", "Automation", "Controls the smart home", (8123,), b"Home Assistant", "/manifest.json"),
    Known("mosquitto", "MQTT broker", "Automation", "Passes messages between devices", (1883,), b"\x20\x02",
          say=b"\x10\x0c\x00\x04MQTT\x04\x02\x00\x0a\x00\x00"),
    Known("pi-hole", "Pi-hole", "Network", "Blocks advertising for the whole network", (80, 8080), b"Pi-hole", "/admin/"),
    Known("nginx-proxy-manager", "Nginx Proxy Manager", "Network", "Gives services names and certificates", (81,), b"Nginx Proxy Manager", "/"),
    Known("jellyfin", "Jellyfin", "Media", "Films, series and music", (8096,), b"Jellyfin", "/System/Info/Public"),
    Known("gitea", "Gitea", "Code", "Hosts Git repositories", (3000, 3001), b"Gitea", "/"),
    Known("minio", "MinIO", "Storage", "Object storage that speaks S3", (9001, 9000), b"MinIO", "/"),
    Known("postgresql", "PostgreSQL", "Database", "Relational database", (5432,), b"", say=b"\x00\x00\x00\x08\x04\xd2\x16\x2f"),
    Known("redis", "Redis", "Database", "Keeps data in memory", (6379,), b"", say=b"PING\r\n"),
)


def answers(known: Known, port: int, timeout: float = 1.0) -> bool:
    host = "127.0.0.1"
    try:
        if known.path is None:
            with socket.create_connection((host, port), timeout) as connection:
                connection.sendall(known.say)
                answer = connection.recv(64)
            if known.id == "postgresql":
                return answer in (b"S", b"N")  # does it speak TLS: yes or no
            if known.id == "redis":
                return answer.startswith((b"+PONG", b"-NOAUTH", b"-DENIED"))
            return answer.startswith(known.sign)
        path = known.path
        for _ in range(4):
            code, headers, body = ask_web(host, port, path, False, timeout)
            headers = {name.lower(): value for name, value in headers.items()}
            if known.sign in body or known.sign.decode() in headers.get("server", ""):
                return True
            target = urlsplit(urljoin(f"http://{host}:{port}{path}", headers.get("location", "")))
            if not 300 <= code < 400 or target.hostname != host or (target.port or 80) != port:
                return False
            path = target.path + (f"?{target.query}" if target.query else "")
    except (OSError, ValueError, http.client.HTTPException):
        pass
    return False


def discover(skip: Iterable[tuple[str, int]] = ()) -> list[ServiceEntry]:
    """Known programs that answer on this device right now."""
    skip = set(skip)
    questions = [(known, port) for known in KNOWN for port in known.ports if ("127.0.0.1", port) not in skip]
    with ThreadPoolExecutor(8) as pool:
        found = [known.entry(port) for (known, port), yes in zip(questions, pool.map(lambda q: answers(*q), questions)) if yes]
    first: dict[str, ServiceEntry] = {}
    for entry in found:
        first.setdefault(entry.id, entry)
    return list(first.values())


class DuplicateId(ValueError):
    pass


class ServiceList:
    def __init__(self, file: JsonFile):
        self._file = file
        self.problem: str | None = None
        self.entries: list[ServiceEntry] | None = None  # None: there is no list yet
        saved = file.read()
        if saved is not None:
            try:
                self.entries = ENTRIES.validate_python(saved)
            except ValidationError as error:
                first = error.errors()[0]
                self.problem = f"{file.path.name} is not used: {'.'.join(map(str, first['loc']))} {first['msg']}"
                self.entries = []
        self.states: dict[str, Service] = {}

    def save(self, entries: list[ServiceEntry]) -> None:
        if len({entry.id for entry in entries}) != len(entries):
            raise DuplicateId("Two services have the same id.")
        self._file.write([entry.model_dump() for entry in entries])
        self.entries, self.problem = entries, None
        same = {entry.id: entry.model_dump() for entry in entries}
        self.states = {id: state for id, state in self.states.items() if state.model_dump(include=set(ServiceEntry.model_fields)) == same.get(id)}

    def check(self) -> list[tuple[Service | None, Service]]:
        """Asks all of them at once. Returns those whose state is new, with the state before."""
        entries = list(self.entries or [])
        with ThreadPoolExecutor(8) as pool:
            now = list(pool.map(check, entries))
        before = self.states
        self.states = {service.id: service for service in now}
        return [(before.get(s.id), s) for s in now if before.get(s.id) is None or before[s.id].status != s.status]

    def all(self) -> list[Service]:
        return [self.states.get(entry.id) or Service(**entry.model_dump()) for entry in self.entries or []]
