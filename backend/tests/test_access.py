"""Who may do what. The first test also covers every route that is added later."""
from dataclasses import replace

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.api.routes import router
from app.core.auth import require_key
from app.main import create_app

from .conftest import WITH_KEY

OPEN = {"GET /api/health", "GET /api/summary", "GET /api/history", "GET /api/events", "GET /api/services", "POST /api/services/check",
        "GET /api/containers", "GET /api/commands", "GET /api/settings"}
LOCKED = [
    ("GET", "/api/key"), ("GET", "/api/services/found"), ("PUT", "/api/services"), ("POST", "/api/containers/web/stop"),
    ("GET", "/api/containers/web/logs"), ("POST", "/api/commands/uname"), ("GET", "/api/files"), ("GET", "/api/files/preview?path=a"),
    ("GET", "/api/files/download?path=a"), ("PUT", "/api/settings"),
]


def test_every_route_is_either_known_to_be_open_or_needs_the_key():
    routes = [route for route in router.routes if isinstance(route, APIRoute)]
    needs_key = {f"{method} {route.path}" for route in routes for method in route.methods
                 if any(dependency.dependency is require_key for dependency in route.dependencies)}
    everything = {f"{method} {route.path}" for route in routes for method in route.methods}
    assert everything - needs_key == OPEN
    assert len(needs_key) == len(LOCKED)


@pytest.mark.parametrize("method, path", LOCKED)
def test_locked_without_the_right_key(client, method, path):
    assert client.request(method, path, json={}).status_code == 401
    assert client.request(method, path, json={}, headers={"X-API-Key": "a-key-only-for-these-testS"}).status_code == 401


@pytest.mark.parametrize("method, path", LOCKED)
def test_locked_for_everybody_if_the_server_has_no_key(settings, method, path):
    with TestClient(create_app(replace(settings, admin_key=None))) as client:
        for headers in ({}, {"X-API-Key": ""}, {"X-API-Key": "None"}, WITH_KEY):
            answer = client.request(method, path, json={}, headers=headers)
            assert answer.status_code == 403 and "ADMIN_API_KEY" in answer.json()["detail"]


def test_the_right_key(client):
    assert client.get("/api/key", headers=WITH_KEY).status_code == 204


def test_wrong_keys_are_noted_once_and_never_shown(client):
    for _ in range(5):
        client.get("/api/key", headers={"X-API-Key": "my-secret-guess"})
    client.get("/api/key")  # no key at all is what every page does first
    found = client.get("/api/events", params={"source": "access"}).json()["events"]
    assert len(found) == 1 and found[0]["severity"] == "WARN"
    assert "my-secret-guess" not in found[0]["message"]


def test_the_settings_do_not_contain_the_key(client):
    assert WITH_KEY["X-API-Key"] not in client.get("/api/settings").text
    assert client.get("/api/settings").json()["key_set"] is True


def test_other_websites_get_no_permission(client):
    answer = client.options("/api/commands/uname", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST",
                                                            "Access-Control-Request-Headers": "x-api-key"})
    assert not [name for name in answer.headers if name.startswith("access-control-")]
