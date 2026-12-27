import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services import telemetry

KEY = "a-key-only-for-these-tests"
WITH_KEY = {"X-API-Key": KEY}


@contextmanager
def web_server(answer):
    """`answer(method, path)` gives (status, headers, body) or (status, body)."""
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def _reply(self):
            asked.append(f"{self.command} {self.path}")
            status, *headers, body = answer(self.command, self.path)
            self.send_response(status)
            for name, value in (headers[0] if headers else {}).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = _reply

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.asked = asked
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def free_port() -> int:
    import socket
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture(autouse=True)
def without_a_search_through_all_processes(monkeypatch):
    """It takes seconds on Windows. test_telemetry.py tests it by itself."""
    monkeypatch.setattr(telemetry, "runs", lambda name: False)


@pytest.fixture
def settings(tmp_path):
    """No services, no Docker, a shared folder and a key. Tests change what they need."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data/services.json").write_text(json.dumps([]))
    (tmp_path / "shared").mkdir()
    return Settings(name="testpi", admin_key=KEY, files_root=tmp_path / "shared", data_dir=tmp_path / "data",
                    web_dir=tmp_path / "web", docker_host=f"tcp://127.0.0.1:{free_port()}")


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as client:
        yield client


def wait_for(look, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := look():
            return found
        time.sleep(0.05)
    raise AssertionError("This did not happen in time")
