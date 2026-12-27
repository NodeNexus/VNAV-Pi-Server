import json
import socket
import threading
from dataclasses import replace

import pytest
from pydantic import ValidationError

from app.core.store import JsonFile
from app.schemas.telemetry import ServiceEntry
from app.services import health_checker
from app.services.health_checker import KNOWN, ServiceList, answers, check, discover

from .conftest import WITH_KEY, free_port, web_server


def entry(**changes) -> dict:
    return {"id": "web", "name": "Web", "port": 80, **changes}


@pytest.mark.parametrize("code, status", [(200, "running"), (302, "running"), (401, "running"), (404, "running"), (500, "unhealthy"), (503, "unhealthy")])
def test_web_check(code, status):
    with web_server(lambda *_: (code, b"")) as server:
        found = check(ServiceEntry(**entry(port=server.server_port, path="/ready?full=1")))
        assert (found.status, server.asked) == (status, ["GET /ready?full=1"])
        assert found.response_ms > 0 and found.checked


def test_nobody_answers():
    for kind in ("http", "https", "tcp"):
        found = check(ServiceEntry(**entry(port=free_port(), check=kind)), timeout=0.5)
        assert (found.status, found.response_ms) == ("stopped", None)


def test_open_port():
    with socket.create_server(("127.0.0.1", 0)) as server:
        assert check(ServiceEntry(**entry(port=server.getsockname()[1], check="tcp"))).status == "running"


@pytest.mark.parametrize("wrong", [
    {"link": "javascript:alert(1)"}, {"link": "data:text/html,x"}, {"link": "//evil.example"}, {"link": "http://"}, {"link": ""},
    {"id": "../x"}, {"id": "Web"}, {"id": ""}, {"name": ""}, {"port": 0}, {"port": 65536}, {"check": "ping"}, {"host": "a b"}, {"host": "-x"},
    {"path": "admin"}, {"path": "/a b"}, {"path": "/a\r\nX: y"}, {"password": "x"},
])
def test_wrong_entries(client, wrong):
    with pytest.raises(ValidationError):
        ServiceEntry(**entry(**wrong))
    assert client.put("/api/services", json=[entry(**wrong)], headers=WITH_KEY).status_code == 422


@pytest.mark.parametrize("good", [{"link": "none"}, {"link": "https://home.example/grafana?x=1"}, {"host": "nas.local"}, {"host": "192.168.1.5"}, {"host": "::1"}, {"path": "/a/b?c=%20"}])
def test_good_entries(good):
    ServiceEntry(**entry(**good))


def test_save_and_read_again(client, settings):
    with web_server(lambda *_: (200, b"")) as server:
        wanted = [entry(port=server.server_port), entry(id="gone", name="Gone", port=free_port(), check="tcp", link="none")]
        saved = client.put("/api/services", json=wanted, headers=WITH_KEY)
        assert [(s["id"], s["status"]) for s in saved.json()] == [("web", "running"), ("gone", "stopped")]
        assert [(s["id"], s["status"]) for s in client.get("/api/services").json()] == [("web", "running"), ("gone", "stopped")]
    again = ServiceList(JsonFile(settings.data_dir / "services.json"))
    assert [e.id for e in again.entries] == ["web", "gone"] and again.problem is None
    assert not list(settings.data_dir.glob("*.new"))

    twice = client.put("/api/services", json=[entry(), entry()], headers=WITH_KEY)
    assert (twice.status_code, twice.json()["detail"]) == (422, "Two services have the same id.")
    assert client.put("/api/services", json=[entry(id=f"s{i}") for i in range(61)], headers=WITH_KEY).status_code == 422
    assert len(client.get("/api/services").json()) == 2


def test_events_only_when_something_changes(client):
    code = [200]
    with web_server(lambda *_: (code[0], b"")) as server:
        client.put("/api/services", json=[entry(port=server.server_port)], headers=WITH_KEY)
        monitor = client.app.state.monitor
        for code[0] in (200, 500, 500, 200, 200):
            client.portal.call(monitor.check_services)
    client.portal.call(monitor.check_services)
    events = client.get("/api/events", params={"source": "services"}).json()["events"]
    assert [event["message"] for event in events] == ["Web does not answer", "Web answers again", "Web answers with an error", "The list of services was changed (1 entries)"]


@pytest.mark.parametrize("content", ["{", "{}", '[{"id": "web"}]', '["x"]'])
def test_a_damaged_list_is_reported_and_kept(tmp_path, content):
    file = tmp_path / "services.json"
    file.write_text(content)
    found = ServiceList(JsonFile(file))
    assert found.all() == [] and file.read_text() == content
    if content != "{":  # not JSON at all counts as no list
        assert found.problem.startswith("services.json is not used")


def known(id: str, port: int):
    return replace(next(k for k in KNOWN if k.id == id), ports=(port,))


def tcp_server(answer: bytes) -> int:
    server = socket.create_server(("127.0.0.1", 0))

    def serve():
        connection, _ = server.accept()
        with connection:
            serve.heard = connection.recv(64)
            connection.sendall(answer)
        server.close()

    threading.Thread(target=serve, daemon=True).start()
    return server.getsockname()[1]


@pytest.mark.parametrize("id, answer, yes", [
    ("redis", b"+PONG\r\n", True), ("redis", b"-NOAUTH Authentication required.\r\n", True), ("redis", b"HTTP/1.1 400 Bad Request", False),
    ("postgresql", b"N", True), ("postgresql", b"S", True), ("postgresql", b"-ERR", False),
    ("mosquitto", b"\x20\x02\x00\x05", True), ("mosquitto", b"\x00", False),
])
def test_recognise_by_the_first_words(id, answer, yes):
    port = tcp_server(answer)
    assert answers(known(id, port), port) is yes


def test_recognise_web_programs():
    def pages(_, path):
        if path == "/admin/":
            return 302, {"Location": "/admin/login"}, b""
        return {"/api/health": (200, b'{"database": "ok"}'), "/admin/login": (200, b"<title>Pi-hole</title>"),
                "/dashboard": (302, {"Location": "http://elsewhere.example/dashboard"}, b"")}.get(path, (200, b"hello"))
    with web_server(pages) as server:
        port = server.server_port
        assert answers(known("grafana", port), port)
        assert answers(known("pi-hole", port), port)
        assert not answers(known("uptime-kuma", port), port)  # other computers are not asked
        assert not answers(known("node-red", port), port)


def test_discovery(monkeypatch, client):
    with web_server(lambda _, path: (200, b'{"database": "ok"}') if path == "/api/health" else (404, b"")) as server:
        port = server.server_port
        monkeypatch.setattr(health_checker, "KNOWN", (known("grafana", port), known("node-red", port), known("jellyfin", free_port())))
        found = client.get("/api/services/found", headers=WITH_KEY).json()
        assert [(e["id"], e["port"], e["link"]) for e in found] == [("grafana", port, "auto")]
        client.put("/api/services", json=found, headers=WITH_KEY)
        assert client.get("/api/services/found", headers=WITH_KEY).json() == []
        assert discover([("127.0.0.1", port)]) == []


def test_first_start_makes_the_list(settings, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    from .conftest import wait_for
    (settings.data_dir / "services.json").unlink()
    with web_server(lambda *_: (200, b"Node-RED")) as server:
        monkeypatch.setattr(health_checker, "KNOWN", (known("node-red", server.server_port),))
        with TestClient(create_app(settings)) as client:
            wait_for(lambda: [s["status"] for s in client.get("/api/services").json()] == ["running"])
            assert "First start: found Node-RED" in client.get("/api/events").text
    assert json.loads((settings.data_dir / "services.json").read_text("utf-8"))[0]["id"] == "node-red"
