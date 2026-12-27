import sys

import pytest

from app.services import terminal_service
from app.services.terminal_service import COMMANDS, Command, run

from .conftest import WITH_KEY


def python(code: str) -> Command:
    return Command("test", "Test", "Test", (sys.executable, "-c", code))


def test_every_command_only_looks():
    assert {c.line[0] for c in COMMANDS.values()} == {"uname", "hostnamectl", "uptime", "ps", "free", "systemctl", "journalctl", "vcgencmd", "df", "lsblk", "ip", "ss", "tailscale", "docker"}
    second = {(c.line[0], c.line[1]) for c in COMMANDS.values() if c.line[0] in ("systemctl", "docker", "tailscale", "vcgencmd")}
    assert second == {("systemctl", "--failed"), ("docker", "ps"), ("docker", "system"), ("tailscale", "status"), ("vcgencmd", "measure_temp"),
                      ("vcgencmd", "measure_clock"), ("vcgencmd", "get_throttled"), ("vcgencmd", "measure_volts")}


def test_run():
    found = run(python("import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"))
    assert (found["output"], found["errors"], found["exit_code"]) == ("out", "err", 3)


def test_what_a_program_ignores_itself_is_not_an_error():
    code = "import sys; print('Failed to query it, ignoring: Access denied\\nreal', file=sys.stderr); sys.exit({})"
    assert run(python(code.format(0)))["errors"] == "real"
    assert run(python(code.format(1)))["errors"].startswith("Failed to query it, ignoring")


def test_commands_do_not_get_the_key(monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "a-key-that-stays-here")
    monkeypatch.setenv("SOMETHING_ELSE", "is passed on")
    found = run(python("import os; print(os.environ.get('ADMIN_API_KEY'), os.environ.get('SOMETHING_ELSE'))"))
    assert found["output"] == "None is passed on"


def test_missing_program():
    found = run(Command("x", "X", "X", ("surely-not-installed",)))
    assert (found["exit_code"], found["errors"]) == (127, "surely-not-installed is not installed on this machine.")


def test_too_slow_and_too_long(monkeypatch):
    monkeypatch.setattr(terminal_service, "TIMEOUT", 0.6)
    assert run(python("import time; time.sleep(30)"))["exit_code"] == 124
    monkeypatch.setattr(terminal_service, "TIMEOUT", 10)
    assert run(python("print('x' * 200000)"))["output"].endswith("x\n… cut off")


def test_only_the_list_can_be_run(client, monkeypatch):
    monkeypatch.setitem(COMMANDS, "test", python("print('hello')"))
    answer = client.post("/api/commands/test", params={"line": "reboot"}, json={"line": ["reboot"], "custom_command": "reboot"}, headers=WITH_KEY)
    assert answer.json()["output"] == "hello"
    for name in ("reboot", "uname%20-a", "uname;reboot", "..%2Funame"):
        assert client.post(f"/api/commands/{name}", headers=WITH_KEY).status_code in (404, 405)
    assert {c["id"] for c in client.get("/api/commands").json()} == set(COMMANDS)


@pytest.mark.skipif(sys.platform == "win32", reason="these are Linux programs")
def test_for_real(client):
    installed = {c["id"]: c["installed"] for c in client.get("/api/commands").json()}
    assert installed["uname"] and installed["df"]
    assert client.post("/api/commands/uname", headers=WITH_KEY).json()["output"].startswith("Linux")
