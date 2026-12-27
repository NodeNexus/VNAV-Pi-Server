"""Against a pretend Docker that answers like the real one. CI also runs these actions against real Docker."""
import json
import socket
import sys
import threading
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import docker_service
from app.services.docker_service import Docker, DockerError, UnknownContainer, split_stream

from .conftest import WITH_KEY, wait_for, web_server

WEB, DB, OLD = "a1" * 32, "b2" * 32, "c3" * 32


class PretendDocker:
    def __init__(self):
        self.states = {WEB: "running", DB: "running", OLD: "exited"}
        self.cpu = {WEB: (1_000, 10_000), DB: (500, 10_000)}
        self.failing = None

    def __call__(self, method, path):
        if self.failing:
            return 500, json.dumps({"message": self.failing}).encode()
        if path == "/containers/json?all=1":
            return 200, json.dumps([
                self._item(OLD, "old", []),
                self._item(WEB, "web", [{"IP": "0.0.0.0", "PrivatePort": 80, "PublicPort": 8080, "Type": "tcp"}, {"IP": "::", "PrivatePort": 80, "PublicPort": 8080, "Type": "tcp"}]),
                self._item(DB, "DB", [{"PrivatePort": 5432, "Type": "tcp"}]),
            ]).encode()
        _, _, container, what = path.split("?")[0].split("/")
        if what == "stats":
            used, system = self.cpu[container]
            memory = {"usage": 900, "limit": 4000, "stats": {"inactive_file": 300}} if container == WEB else {}
            return 200, json.dumps({"cpu_stats": {"cpu_usage": {"total_usage": used}, "system_cpu_usage": system, "online_cpus": 4}, "memory_stats": memory}).encode()
        if what == "json":
            return 200, json.dumps({"Config": {"Tty": container == DB}}).encode()
        if what == "logs":
            return 200, b"plain \xe2\x9c\x93\n" if container == DB else b"\x01\0\0\0\0\0\0\x06hello\n\x02\0\0\0\0\0\0\x07oh no!\n"
        if what == "start" and self.states[container] == "running":
            return 304, b""
        if what == "stop" and container == DB:
            return 409, json.dumps({"message": "it is busy"}).encode()
        self.states[container] = "exited" if what == "stop" else "running"
        return 204, b""

    def _item(self, id, name, ports):
        up = self.states[id] == "running"
        return {"Id": id, "Names": [f"/{name}"], "Image": f"{name.lower()}:latest", "State": self.states[id], "Created": 1_790_000_000,
                "Status": "Up 2 days" if up else "Exited (137) 1 second ago", "Ports": ports}


@pytest.fixture
def pretend():
    docker = PretendDocker()
    with web_server(docker) as server:
        docker.address = f"tcp://127.0.0.1:{server.server_port}"
        docker.asked = server.asked
        yield docker


def test_list(pretend):
    found = Docker(pretend.address).containers()
    assert [(c.name, c.id, c.state) for c in found] == [("DB", DB[:12], "running"), ("web", WEB[:12], "running"), ("old", OLD[:12], "exited")]
    assert [c.ports for c in found] == [["5432/tcp"], ["8080 → 80/tcp"], []]
    assert not [path for path in pretend.asked if "stats" in path]


def test_measurements(pretend, monkeypatch):
    monkeypatch.setattr(docker_service, "STATS_FOR", 0)
    docker = Docker(pretend.address)
    first = {c.name: c for c in docker.containers(with_stats=True)}
    assert (first["web"].cpu_percent, first["web"].memory_used, first["web"].memory_limit) == (None, 600, 4000)
    pretend.cpu = {WEB: (1_500, 12_000), DB: (500, 12_000)}
    second = {c.name: c for c in docker.containers(with_stats=True)}
    assert second["web"].cpu_percent == 100.0  # a quarter of four cores is one full core
    assert (second["DB"].cpu_percent, second["DB"].memory_used) == (0.0, None)  # memory is not counted there: say so
    assert (second["old"].cpu_percent, second["old"].memory_used) == (None, None)


def test_many_visitors_ask_docker_only_once(pretend):
    docker = Docker(pretend.address)
    for _ in range(5):
        docker.containers(with_stats=True)
    assert len([path for path in pretend.asked if "stats" in path]) == 2


def test_logs(pretend):
    docker = Docker(pretend.address)
    assert docker.logs("web", 50) == "hello\noh no!\n"
    assert docker.logs(DB[:12], 50) == "plain ✓\n"
    assert pretend.asked[-1].endswith("&tail=50")
    assert split_stream(b"\x01\0\0\0\0\0\0\x05cut") == b"cut" and split_stream(b"\x01\0") == b""


def test_only_listed_containers_reach_docker(pretend):
    docker = Docker(pretend.address)
    for name in ("nobody", "../images/web", "web/../db", "", "WEB"):
        with pytest.raises(UnknownContainer):
            docker.act(name, "stop")
    assert set(pretend.asked) == {"GET /containers/json?all=1"}


@pytest.mark.parametrize("address, says", [("unix:///does/not/exist.sock", "not installed or not running|cannot be reached on this system"),
                                           ("tcp://127.0.0.1:1", "does not answer"), ("ssh://pi@home", "must start with")])
def test_no_docker(address, says):
    with pytest.raises(DockerError, match=says):
        Docker(address).containers()


def test_through_the_api(settings, pretend):
    with TestClient(create_app(replace(settings, docker_host=pretend.address))) as client:
        found = client.get("/api/containers").json()
        assert found["available"] and len(found["containers"]) == 3
        wait_for(lambda: client.get("/api/summary").json().get("containers") == {"running": 2, "total": 3})

        assert client.post("/api/containers/web/stop", headers=WITH_KEY).json() == {"message": "web was stopped"}
        assert pretend.states[WEB] == "exited" and pretend.asked[-2].endswith("/stop?t=10")
        assert client.post("/api/containers/web/stop").status_code == 401
        messages = [event["message"] for event in client.get("/api/events", params={"source": "docker"}).json()["events"]]
        assert messages == ["web: running → Exited (137) 1 second ago"]

        busy = client.post("/api/containers/DB/stop", headers=WITH_KEY)
        assert (busy.status_code, busy.json()["detail"]) == (502, "Docker said: it is busy")
        assert client.post("/api/containers/nobody/stop", headers=WITH_KEY).status_code == 404
        assert client.post("/api/containers/web/remove", headers=WITH_KEY).status_code == 422
        assert client.get("/api/containers/web/logs", headers=WITH_KEY).text == "hello\noh no!\n"


def test_docker_goes_away(settings, pretend):
    with TestClient(create_app(replace(settings, docker_host=pretend.address))) as client:
        monitor = client.app.state.monitor
        monitor._look_at_docker()
        pretend.failing = "out of order"
        monitor._look_at_docker()
        monitor._look_at_docker()
        assert client.get("/api/containers").json() == {"available": False, "problem": "Docker said: out of order", "containers": []}
        events = client.get("/api/events", params={"source": "docker"}).json()["events"]
        assert [event["message"] for event in events] == ["Docker said: out of order"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no Unix sockets in Python")
def test_over_the_socket(tmp_path):
    path = str(tmp_path / "docker.sock")
    server = socket.socket(socket.AF_UNIX)
    server.bind(path)
    server.listen()

    def answer():
        connection, _ = server.accept()
        with connection:
            assert connection.recv(1000).startswith(b"GET /containers/json?all=1 HTTP/1.1\r\n")
            connection.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n[]")

    threading.Thread(target=answer, daemon=True).start()
    assert Docker(f"unix://{path}").containers() == []
    server.close()
