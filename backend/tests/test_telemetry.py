from collections import namedtuple
from pathlib import Path
from threading import Thread
from types import SimpleNamespace as Thing

import psutil
import pytest

from app.services import telemetry
from app.services.telemetry import CpuShare, Every, Rates, Telemetry, default_route, parse_power, read_disks, read_model, read_os, read_temperature, runs


def write(root: Path, name: str, text: str) -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text, "utf-8")


def test_model(tmp_path):
    assert read_model(tmp_path) is None
    write(tmp_path, "sys/class/dmi/id/product_name", "Default string\n")
    assert read_model(tmp_path) is None
    write(tmp_path, "sys/class/dmi/id/product_name", "ThinkCentre M75q\n")
    assert read_model(tmp_path) == "ThinkCentre M75q"
    write(tmp_path, "sys/firmware/devicetree/base/model", "Raspberry Pi 4 Model B Rev 1.5\0")
    assert read_model(tmp_path) == "Raspberry Pi 4 Model B Rev 1.5"


def test_operating_system(tmp_path):
    assert read_os(tmp_path)  # something true about this computer
    write(tmp_path, "etc/os-release", 'NAME="Debian GNU/Linux"\nPRETTY_NAME="Debian GNU/Linux 13 (trixie)"\nID=debian\n')
    assert read_os(tmp_path) == "Debian GNU/Linux 13 (trixie)"


def test_temperature_is_none_and_not_a_guess_without_a_sensor(monkeypatch):
    monkeypatch.setattr(psutil, "sensors_temperatures", lambda: {}, raising=False)
    assert read_temperature() is None
    monkeypatch.delattr(psutil, "sensors_temperatures", raising=False)
    assert read_temperature() is None


@pytest.mark.parametrize("celsius, status", [(42.842, "normal"), (69.9, "normal"), (70.0, "warm"), (79.9, "warm"), (80.0, "hot")])
def test_temperature(monkeypatch, celsius, status):
    sensors = {"nvme": [Thing(current=95.0)], "empty": [], "cpu_thermal": [Thing(current=celsius)]}
    monkeypatch.setattr(psutil, "sensors_temperatures", lambda: sensors, raising=False)
    found = read_temperature()
    assert (found.celsius, found.status, found.sensor) == (round(celsius, 1), status, "cpu_thermal")


def test_power():
    assert parse_power("throttled=0x0\n").model_dump() == {"now": [], "since_start": []}
    found = parse_power("throttled=0x50005\n")
    assert found.now == ["The supply voltage is too low", "The processor is slowed down"] == found.since_start
    assert parse_power("throttled=0x80000\n").since_start == ["The soft temperature limit is reached"]
    assert parse_power("Can't open device file: /dev/vcio") is None


ROUTES = """Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT
wlan0\t00000000\t0101A8C0\t0003\t0\t0\t600\t00000000\t0\t0\t0
eth0\t00000000\tFE01A8C0\t0003\t0\t0\t100\t00000000\t0\t0\t0
eth0\t0001A8C0\t00000000\t0001\t0\t0\t100\t00FFFFFF\t0\t0\t0
"""


def test_gateway():
    assert default_route(ROUTES) == ("eth0", "192.168.1.254")
    assert default_route(ROUTES.splitlines()[0]) is None and default_route("") is None


def test_rates():
    rate = Rates()
    assert rate("in", 1000, 10.0) is None
    assert rate("in", 5000, 12.0) == 2000
    assert rate("in", 5000, 14.0) == 0
    assert rate("in", 100, 16.0) == 0  # the counter began again
    assert rate("in", 200, 16.0) is None  # no time has passed
    assert rate("out", 7, 16.0) is None


Times = namedtuple("Times", "user nice system idle iowait guest guest_nice")


def test_processor_load(monkeypatch):
    looks = iter([
        [Times(100, 0, 0, 100, 0, 0, 0), Times(100, 0, 0, 100, 0, 0, 0)],
        [Times(130, 0, 20, 140, 10, 30, 0), Times(100, 0, 0, 200, 0, 0, 0)],  # 50 of 100 busy (the guest is part of user), and idle
        [Times(130, 0, 20, 140, 10, 30, 0), Times(100, 0, 0, 200, 0, 0, 0)],
    ])
    monkeypatch.setattr(psutil, "cpu_times", lambda percpu: next(looks))
    share = CpuShare()
    assert share() == (25.0, [50.0, 0.0])
    assert share() == (0.0, [0.0, 0.0])


def test_processor_load_from_changing_threads(monkeypatch):
    """The loop measures from whatever thread is free. psutil.cpu_percent answers 0 in every new one."""
    ticks = iter(range(100))
    monkeypatch.setattr(psutil, "cpu_times", lambda percpu: [Times(3 * (n := next(ticks)), 0, 0, n, 0, 0, 0)])
    reader, found = Telemetry(), []
    for _ in range(4):
        thread = Thread(target=lambda: found.append(reader.read().cpu.percent))
        thread.start()
        thread.join()
    assert found == [75.0] * 4


Part = namedtuple("Part", "device mountpoint fstype opts")
Usage = namedtuple("Usage", "total used free percent")


def disks(monkeypatch, parts, broken=()):
    monkeypatch.setattr(psutil, "disk_partitions", lambda all: [Part(*part, "") for part in parts])

    def usage(mount):
        if mount in broken:
            raise PermissionError(mount)
        return Usage(100, 25, 75, 25.0)
    monkeypatch.setattr(psutil, "disk_usage", usage)


def test_disks(monkeypatch):
    disks(monkeypatch, [("/dev/sda1", "/media/usb", "ext4"), ("/dev/mmcblk0p2", "/", "ext4"), ("/dev/mmcblk0p2", "/var/lib/docker", "ext4"),
                        ("/dev/loop0", "/snap/core/1", "squashfs"), ("/dev/sdb1", "/media/locked", "ext4")], broken=("/media/locked",))
    assert [(d.mount, d.device) for d in read_disks(Path("/"))] == [("/", "/dev/mmcblk0p2"), ("/media/usb", "/dev/sda1")]


def test_disks_from_inside_a_container(monkeypatch):
    disks(monkeypatch, [("/dev/mmcblk0p2", "/etc/hosts", "ext4"), ("/dev/mmcblk0p2", "/host", "ext4"), ("/dev/mmcblk0p1", "/host/boot/firmware", "vfat"),
                        ("/dev/sda1", "/hostage", "ext4")])
    assert [d.mount for d in read_disks(Path("/host"))] == ["/", "/boot/firmware"]


@pytest.mark.parametrize("real", [True, False], ids=["a machine with a card", "an LXC container"])
def test_a_vpn_is_not_counted_twice(tmp_path, monkeypatch, real):
    for card in ("eth0/device" if real else "eth0", "tailscale0", "docker0", "lo"):
        (tmp_path / "sys/class/net" / card).mkdir(parents=True)
    write(tmp_path, "proc/net/route", ROUTES)
    address = lambda ip: [Thing(family=telemetry.socket.AF_INET, address=ip, netmask="255.255.255.0"), Thing(family=psutil.AF_LINK, address="00:00:00:00:00:00", netmask=None)]
    monkeypatch.setattr(psutil, "net_if_addrs", lambda: {"lo": address("127.0.0.1"), "eth0": address("192.168.1.20"), "tailscale0": address("100.100.1.2"), "docker0": address("172.17.0.1")})
    monkeypatch.setattr(psutil, "net_if_stats", lambda: {name: Thing(isup=True, speed=1000 if name == "eth0" else 65535) for name in ("lo", "eth0", "tailscale0", "docker0")})
    bytes_in = iter([0, 5000])
    monkeypatch.setattr(psutil, "net_io_counters", lambda pernic: dict.fromkeys(("lo", "eth0", "tailscale0", "docker0"), Thing(bytes_recv=next(bytes_in), bytes_sent=0)))
    clock = iter([100.0, 110.0])
    reader = Telemetry(tmp_path)
    reader._network(next(clock))
    found = reader._network(next(clock))
    assert (found.download, found.upload) == (500.0, 0.0)
    assert (found.local_ip, found.gateway, found.tailscale_ip) == ("192.168.1.20", "192.168.1.254", "100.100.1.2")
    assert [(i.name, i.physical, i.speed_mbps, i.mac) for i in found.interfaces if i.name in ("eth0", "docker0")] == [("eth0", real, 1000, None), ("docker0", False, None, None)]


def test_an_address_that_only_looks_like_tailscale(monkeypatch, tmp_path):
    entry = [Thing(family=telemetry.socket.AF_INET, address="100.1.2.3", netmask="255.0.0.0")]
    monkeypatch.setattr(psutil, "net_if_addrs", lambda: {"eth0": entry, "tailscale0": entry})
    monkeypatch.setattr(psutil, "net_if_stats", lambda: {"eth0": Thing(isup=True, speed=0), "tailscale0": Thing(isup=True, speed=0)})
    monkeypatch.setattr(psutil, "net_io_counters", lambda pernic: {})
    assert Telemetry(tmp_path)._network(1.0).tailscale_ip is None


def test_slow_answers_are_kept(monkeypatch):
    now, asked = [100.0], []
    monkeypatch.setattr(telemetry.time, "monotonic", lambda: now[0])
    ask = Every(30, lambda: asked.append(1) or len(asked))
    assert [ask(), ask()] == [1, 1]
    now[0] += 31
    assert ask() == 2


def test_search_for_a_process():
    assert runs(psutil.Process().name().lower()[:6])
    assert not runs("surely-not-running")


def test_this_computer_for_real():
    found = Telemetry().read()
    assert found.memory.total > 0 and 0 <= found.memory.percent <= 100
    assert found.disks and found.cpu.cores and found.uptime_seconds > 0
