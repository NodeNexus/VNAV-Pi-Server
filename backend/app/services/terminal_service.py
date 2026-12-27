"""A fixed list of commands that only look. There is no way to send your own."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass

TIMEOUT = 10
LONGEST = 100_000


@dataclass(frozen=True)
class Command:
    id: str
    label: str
    group: str
    line: tuple[str, ...]


COMMANDS = {command.id: command for command in (
    Command("uname", "Kernel", "System", ("uname", "-a")),
    Command("hostnamectl", "About this machine", "System", ("hostnamectl",)),
    Command("uptime", "Uptime and load", "System", ("uptime",)),
    Command("top", "Busiest processes", "System", ("ps", "-eo", "pid,user,pcpu,pmem,etime,comm", "--sort=-pcpu")),
    Command("free", "Memory", "System", ("free", "-h")),
    Command("failed", "Failed services", "System", ("systemctl", "--failed", "--no-pager")),
    Command("journal", "Last system messages", "System", ("journalctl", "-n", "100", "--no-pager", "-o", "short-iso")),
    Command("temperature", "Temperature", "Raspberry Pi", ("vcgencmd", "measure_temp")),
    Command("clock", "Processor speed", "Raspberry Pi", ("vcgencmd", "measure_clock", "arm")),
    Command("throttled", "Power and throttling", "Raspberry Pi", ("vcgencmd", "get_throttled")),
    Command("volts", "Core voltage", "Raspberry Pi", ("vcgencmd", "measure_volts", "core")),
    Command("df", "Free space", "Disks", ("df", "-h", "-x", "tmpfs", "-x", "devtmpfs", "-x", "overlay")),
    Command("lsblk", "Disks and partitions", "Disks", ("lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL")),
    Command("ip", "Addresses", "Network", ("ip", "-br", "address")),
    Command("route", "Routes", "Network", ("ip", "route")),
    Command("ports", "Open ports", "Network", ("ss", "-tuln")),
    Command("tailscale", "Tailscale", "Network", ("tailscale", "status")),
    Command("docker", "Containers", "Docker", ("docker", "ps", "-a")),
    Command("docker-disk", "Space used by Docker", "Docker", ("docker", "system", "df")),
)}


def listing() -> list[dict]:
    return [{"id": c.id, "label": c.label, "group": c.group, "line": " ".join(c.line), "installed": shutil.which(c.line[0]) is not None}
            for c in COMMANDS.values()]


def run(command: Command) -> dict:
    started = time.perf_counter()
    without_key = {name: value for name, value in os.environ.items() if name != "ADMIN_API_KEY"}
    try:
        done = subprocess.run(command.line, capture_output=True, stdin=subprocess.DEVNULL, timeout=TIMEOUT,
                              env={**without_key, "LC_ALL": "C.UTF-8", "COLUMNS": "160", "SYSTEMD_COLORS": "0"})
        output, errors, code = done.stdout, done.stderr, done.returncode
        if code == 0:  # "Failed to query hardware serial, ignoring: Access denied" is nothing to show in red
            errors = b"\n".join(line for line in errors.splitlines() if b", ignoring: " not in line)
    except FileNotFoundError:
        output, errors, code = b"", f"{command.line[0]} is not installed on this machine.".encode(), 127
    except subprocess.TimeoutExpired as late:
        output, errors, code = late.stdout or b"", f"Stopped after {TIMEOUT} seconds.".encode(), 124

    def text(data: bytes) -> str:
        shown = data.decode("utf-8", errors="replace").rstrip()
        return shown if len(shown) <= LONGEST else shown[:LONGEST] + "\n… cut off"

    return {"line": " ".join(command.line), "output": text(output), "errors": text(errors), "exit_code": code,
            "seconds": round(time.perf_counter() - started, 2)}
