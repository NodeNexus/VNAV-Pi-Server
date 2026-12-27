import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import create_app
from app.schemas.telemetry import Power, Temperature
from app.services.events import EventLog

from .conftest import WITH_KEY, wait_for


def ready(client):
    return wait_for(lambda: (answer := client.get("/api/summary")).status_code == 200 and answer.json())


def test_values_arrive(client):
    assert client.get("/api/summary").status_code == 503  # nothing is made up while there is nothing
    found = ready(client)
    assert found["name"] == "testpi" and found["containers"] is None and found["services"] == {"running": 0, "total": 0}
    with client.websocket_connect("/ws/telemetry") as socket:
        first, second = json.loads(socket.receive_text()), json.loads(socket.receive_text())
    assert second["time"] > first["time"]
    history = client.get("/api/history", params={"range": "1h"}).json()
    assert history["step_seconds"] == 15 and history["points"][-1]["memory"] > 0
    assert client.get("/api/history", params={"range": "1y"}).status_code == 422


@pytest.mark.parametrize("origin, allowed", [(None, True), ("http://testserver", True), ("https://testserver", True), ("http://evil.example", False), ("null", False)])
def test_other_websites_cannot_listen(client, origin, allowed):
    ready(client)
    headers = {"Origin": origin} if origin else {}
    if allowed:
        with client.websocket_connect("/ws/telemetry", headers=headers) as socket:
            assert json.loads(socket.receive_text())["cpu"]
    else:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/ws/telemetry", headers=headers):
                pass


def test_settings_survive_a_restart(settings):
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/settings").json()["sampling_interval"] == 2
        for wrong in (0.1, 11, "fast", None):
            assert client.put("/api/settings", json={"sampling_interval": wrong}, headers=WITH_KEY).status_code == 422
        assert client.put("/api/settings", json={"sampling_interval": 5}, headers=WITH_KEY).json()["sampling_interval"] == 5
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/settings").json()["sampling_interval"] == 5
    (settings.data_dir / "settings.json").write_text('{"sampling_interval": "often"}')
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/settings").json()["sampling_interval"] == 2


def test_the_page(settings):
    with TestClient(create_app(settings)) as client:
        assert client.get("/").status_code == 503 and "npm run build" in client.get("/").text
    (settings.web_dir / "assets").mkdir(parents=True)
    (settings.web_dir / "index.html").write_text("<h1>hello</h1>")
    (settings.web_dir / "assets/app-1a2b.js").write_text("1")
    with TestClient(create_app(replace(settings))) as client:
        page = client.get("/")
        assert "hello" in page.text and page.headers["cache-control"] == "no-cache"
        assert "default-src 'self'" in page.headers["content-security-policy"] and page.headers["x-content-type-options"] == "nosniff"
        assert "immutable" in client.get("/assets/app-1a2b.js").headers["cache-control"]
        assert client.get("/assets/nothing.js").headers["cache-control"] == "no-cache"
        assert client.get("/api/nothing").status_code == 404
        assert client.get("/%2e%2e/data/services.json").status_code == 404


def test_events_about_heat_and_power(client):
    reading = client.app.state.monitor._telemetry.read()
    monitor = client.app.state.monitor
    monitor.events = EventLog()

    def look(celsius, *problems):
        status = "hot" if celsius >= 80 else "warm" if celsius >= 70 else "normal"
        monitor._notice(reading.model_copy(update={"temperature": Temperature(celsius=celsius, status=status, sensor="cpu_thermal"), "power": Power(now=list(problems), since_start=[])}))

    for celsius in (60, 81, 79, 82, 76, 74, 70):
        look(celsius)
    look(60, "The supply voltage is too low")
    look(60, "The supply voltage is too low")
    look(60)
    assert [event.message for event in reversed(monitor.events.newest())] == [
        "The processor is at 81 °C. A Raspberry Pi slows down from 80 °C.", "The processor has cooled down to 74 °C.",
        "The supply voltage is too low", "No longer: the supply voltage is too low"]


def test_event_list():
    log = EventLog(size=3)
    for i in range(5):
        log.add("INFO", "a", f"message {i}")
    log.add("WARN", "b", "Something Else")
    log.add("WARN", "b", "Something Else")
    assert [event.message for event in log.newest()] == ["Something Else", "message 4", "message 3"]
    assert [event.id for event in log.newest(severity="INFO")] == [5, 4]
    assert len(log.newest(search="else")) == 1 and len(log.newest(source="a", limit=1)) == 1 and log.sources() == ["a", "b"]
