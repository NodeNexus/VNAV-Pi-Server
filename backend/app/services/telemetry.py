"""Reads the values of this machine. What cannot be read is None, never a guess."""
from __future__ import annotations

import ipaddress
import os
import platform
import re
import shutil
import socket
import struct
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import psutil

from app.schemas.telemetry import Cpu, Disk, Interface, Memory, Network, Power, Reading, Temperature

TAILNET = ipaddress.ip_network("100.64.0.0/10")
CPU_SENSORS = ("cpu_thermal", "soc_thermal", "coretemp", "k10temp", "zenpower")
WARM, HOT = 70.0, 80.0  # a Raspberry Pi slows itself down from 80 °C
NO_MODEL = {"", "none", "default string", "system product name", "to be filled by o.e.m."}
VIRTUAL = re.compile(r"lo\b|loopback|docker|br-|veth|virbr|vethernet|tailscale|tun|tap|wg|isatap|teredo", re.I)
POWER_BITS = {
    0: "The supply voltage is too low",
    1: "The processor speed is capped",
    2: "The processor is slowed down",
    3: "The soft temperature limit is reached",
}


def read_text(path: Path) -> str | None:
    try:
        return path.read_text("utf-8", errors="replace").strip("\0 \r\n\t")
    except OSError:
        return None


def read_model(root: Path) -> str | None:
    """"Raspberry Pi 5 Model B Rev 1.0", or the product name of a PC."""
    for place in ("sys/firmware/devicetree/base/model", "sys/class/dmi/id/product_name"):
        model = read_text(root / place)
        if model and model.lower() not in NO_MODEL:
            return model
    return None


def read_os(root: Path) -> str:
    found = re.search(r'^PRETTY_NAME="?([^"\n]+)', read_text(root / "etc/os-release") or "", re.M)
    return found[1] if found else f"{platform.system()} {platform.release()}".strip()


def read_temperature() -> Temperature | None:
    try:
        sensors = psutil.sensors_temperatures()
    except (AttributeError, OSError):  # Windows and macOS have no such function
        return None
    names = [name for name in (*CPU_SENSORS, *sensors) if sensors.get(name)]
    if not names:
        return None
    celsius = max(sensor.current for sensor in sensors[names[0]])
    status = "hot" if celsius >= HOT else "warm" if celsius >= WARM else "normal"
    return Temperature(celsius=round(celsius, 1), status=status, sensor=names[0])


def read_fan() -> int | None:
    try:
        fans = psutil.sensors_fans()
    except (AttributeError, OSError):
        return None
    return next((int(fan.current) for group in fans.values() for fan in group), None)


def parse_power(text: str) -> Power | None:
    """The answer of `vcgencmd get_throttled`, for example throttled=0x50005."""
    found = re.search(r"throttled=0x([0-9a-fA-F]+)", text)
    if not found:
        return None
    flags = int(found[1], 16)
    return Power(now=[name for bit, name in POWER_BITS.items() if flags >> bit & 1],
                 since_start=[name for bit, name in POWER_BITS.items() if flags >> (bit + 16) & 1])


def read_power() -> Power | None:
    tool = shutil.which("vcgencmd")
    if not tool:
        return None
    try:
        answer = subprocess.run([tool, "get_throttled"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_power(answer.stdout)


def read_disks(root: Path) -> list[Disk]:
    """Every mounted disk once. In a container the disks of the host are below `root`."""
    inside = root.as_posix().rstrip("/")
    found: dict[str, Disk] = {}
    for part in sorted(psutil.disk_partitions(all=False), key=lambda part: len(part.mountpoint)):
        mount = part.mountpoint
        if inside:
            if mount != inside and not mount.startswith(inside + "/"):
                continue
            mount = mount[len(inside):] or "/"
        if part.device in found or part.fstype in ("squashfs", "iso9660", "udf", "erofs"):
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        if usage.total:
            found[part.device] = Disk(mount=mount, device=part.device, filesystem=part.fstype, total=usage.total,
                                      used=usage.used, free=usage.free, percent=round(usage.percent, 1))
    return list(found.values())


def default_route(text: str) -> tuple[str, str] | None:
    """Interface and gateway of the best default route in /proc/net/route."""
    routes = []
    for line in text.splitlines()[1:]:
        part = line.split()
        if len(part) > 6 and part[1] == "00000000" and part[7] == "00000000" and int(part[3], 16) & 2:
            routes.append((int(part[6]), part[0], socket.inet_ntoa(struct.pack("<L", int(part[2], 16)))))
    return min(routes)[1:] if routes else None


def outgoing_ip() -> str | None:
    """The address this machine uses to reach others. Nothing is sent: UDP has no handshake."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
            address = probe.getsockname()[0]
        except OSError:
            return None
    return None if address.startswith(("127.", "0.")) else address


def is_physical(name: str, root: Path) -> bool:
    """Traffic through a VPN or a bridge also passes the real card, so only real cards count."""
    folder = root / "sys/class/net"
    if folder.is_dir():
        return (folder / name / "device").exists()
    return not VIRTUAL.match(name)


def runs(name: str) -> bool:
    return any((process.info["name"] or "").lower().startswith(name) for process in psutil.process_iter(["name"]))


class Every:
    """Keeps an answer for some seconds, for things that are slow to ask."""

    def __init__(self, seconds: float, ask: Callable[[], Any]):
        self._seconds, self._ask = seconds, ask
        self._until, self._answer = 0.0, None

    def __call__(self) -> Any:
        now = time.monotonic()
        if now >= self._until:
            self._answer, self._until = self._ask(), now + self._seconds
        return self._answer


class Rates:
    """Turns growing counters into values per second."""

    def __init__(self) -> None:
        self._last: dict[str, tuple[float, int]] = {}

    def __call__(self, name: str, count: int, now: float) -> float | None:
        before = self._last.get(name)
        self._last[name] = (now, count)
        if before is None or now <= before[0]:
            return None
        return round(max(0.0, (count - before[1]) / (now - before[0])), 1)


class CpuShare:
    """Busy time between two looks, in percent. psutil has this too, but remembers the last look per thread."""

    def __init__(self) -> None:
        self._last = self._look()

    @staticmethod
    def _look() -> list[tuple[float, float]]:
        found = []
        for times in psutil.cpu_times(percpu=True):
            total = sum(times) - getattr(times, "guest", 0) - getattr(times, "guest_nice", 0)  # already part of user and nice
            found.append((total - times.idle - getattr(times, "iowait", 0), total))
        return found

    def __call__(self) -> tuple[float, list[float]]:
        before, self._last = self._last, self._look()
        parts = [(max(0.0, busy - busy_before), max(0.0, total - total_before))
                 for (busy, total), (busy_before, total_before) in zip(self._last, before)]

        def percent(busy: float, total: float) -> float:
            return round(min(100.0, 100 * busy / total), 1) if total else 0.0

        return percent(sum(busy for busy, _ in parts), sum(total for _, total in parts)), [percent(*part) for part in parts]


class Telemetry:
    """Is asked by one loop only. Several visitors therefore never disturb the rates."""

    def __init__(self, root: Path = Path("/")):
        self._root = root
        self._model, self._os = read_model(root), read_os(root)
        self._rate = Rates()
        self._disks = Every(10, lambda: read_disks(root))
        self._power = Every(30, read_power)
        self._tunnel = Every(30, lambda: runs("cloudflared"))
        self._share = CpuShare()

    def read(self) -> Reading:
        now = time.monotonic()
        disk = psutil.disk_io_counters()
        return Reading(
            time=time.time(),
            model=self._model,
            os=self._os,
            kernel=platform.release(),
            architecture=platform.machine(),
            uptime_seconds=max(0.0, time.time() - psutil.boot_time()),
            cpu=self._cpu(),
            memory=self._memory(),
            temperature=read_temperature(),
            fan_rpm=read_fan(),
            power=self._power(),
            disks=self._disks(),
            disk_read=self._rate("disk read", disk.read_bytes, now) if disk else None,
            disk_write=self._rate("disk write", disk.write_bytes, now) if disk else None,
            network=self._network(now),
        )

    def _cpu(self) -> Cpu:
        frequency = psutil.cpu_freq()
        percent, cores = self._share()
        return Cpu(
            percent=percent,
            cores=cores,
            physical_cores=psutil.cpu_count(logical=False),
            frequency_mhz=round(frequency.current) if frequency and frequency.current else None,
            load=tuple(round(value, 2) for value in os.getloadavg()) if hasattr(os, "getloadavg") else None,
        )

    @staticmethod
    def _memory() -> Memory:
        memory, swap = psutil.virtual_memory(), psutil.swap_memory()
        return Memory(
            total=memory.total, available=memory.available, used=memory.total - memory.available,
            percent=round(100 * (memory.total - memory.available) / memory.total, 1),
            cached=getattr(memory, "cached", None),
            swap_total=swap.total, swap_used=swap.used, swap_percent=round(swap.percent, 1),
        )

    def _network(self, now: float) -> Network:
        states, counters = psutil.net_if_stats(), psutil.net_io_counters(pernic=True)
        interfaces = []
        for name, addresses in psutil.net_if_addrs().items():
            ipv4 = next((a for a in addresses if a.family == socket.AF_INET), None)
            mac = next((a.address for a in addresses if a.family == psutil.AF_LINK), None)
            state, counter = states.get(name), counters.get(name)
            received, sent = (counter.bytes_recv, counter.bytes_sent) if counter else (0, 0)
            interfaces.append(Interface(
                name=name,
                ip=ipv4.address if ipv4 else None,
                netmask=ipv4.netmask if ipv4 else None,
                mac=mac if mac and mac.strip("0:-") else None,
                up=bool(state and state.isup),
                speed_mbps=state.speed if state and 0 < state.speed < 65535 else None,
                physical=is_physical(name, self._root),
                received=received, sent=sent,
                download=self._rate(f"{name} in", received, now), upload=self._rate(f"{name} out", sent, now),
            ))

        def total(rates: list[float | None]) -> float | None:
            known = [rate for rate in rates if rate is not None]
            return round(sum(known), 1) if known else None

        route = default_route(read_text(self._root / "proc/net/route") or "")
        cards = [interface for interface in interfaces if interface.physical]
        if not cards and route:  # inside an LXC container the way out is a virtual card
            cards = [interface for interface in interfaces if interface.name == route[0]]
        return Network(
            download=total([card.download for card in cards]),
            upload=total([card.upload for card in cards]),
            local_ip=next((i.ip for i in interfaces if route and i.name == route[0] and i.ip), None) or outgoing_ip(),
            gateway=route[1] if route else None,
            tailscale_ip=next((i.ip for i in interfaces if i.up and i.ip and i.name.lower().startswith("tailscale")
                               and ipaddress.ip_address(i.ip) in TAILNET), None),
            cloudflare_tunnel=self._tunnel(),
            interfaces=interfaces,
        )
