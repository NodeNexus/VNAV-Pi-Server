"""What the API sends. A value that cannot be read is null, never a guess."""
from __future__ import annotations

from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Cpu(BaseModel):
    percent: float
    cores: list[float]
    physical_cores: int | None = None
    frequency_mhz: float | None = None
    load: tuple[float, float, float] | None = None


class Memory(BaseModel):
    total: int
    used: int
    available: int
    percent: float
    cached: int | None = None
    swap_total: int
    swap_used: int
    swap_percent: float


class Temperature(BaseModel):
    celsius: float
    status: Literal["normal", "warm", "hot"]
    sensor: str


class Power(BaseModel):
    """What the firmware of a Raspberry Pi says about its supply and speed."""
    now: list[str]
    since_start: list[str]


class Disk(BaseModel):
    mount: str
    device: str
    filesystem: str
    total: int
    used: int
    free: int
    percent: float


class Interface(BaseModel):
    name: str
    ip: str | None = None
    netmask: str | None = None
    mac: str | None = None
    up: bool
    speed_mbps: int | None = None
    physical: bool
    received: int
    sent: int
    download: float | None = None
    upload: float | None = None


class Network(BaseModel):
    download: float | None = None
    upload: float | None = None
    local_ip: str | None = None
    gateway: str | None = None
    tailscale_ip: str | None = None
    cloudflare_tunnel: bool
    interfaces: list[Interface]


class Count(BaseModel):
    running: int
    total: int


class Reading(BaseModel):
    """One look at the machine. Rates are in bytes per second."""
    time: float
    model: str | None
    os: str
    kernel: str
    architecture: str
    uptime_seconds: float
    cpu: Cpu
    memory: Memory
    temperature: Temperature | None
    fan_rpm: int | None
    power: Power | None
    disks: list[Disk]
    disk_read: float | None
    disk_write: float | None
    network: Network


class Snapshot(Reading):
    name: str
    services: Count
    containers: Count | None


class ServiceEntry(BaseModel):
    """A program to watch, as it is written in services.json."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")
    name: str = Field(min_length=1, max_length=60)
    description: str = Field("", max_length=160)
    category: str = Field("Other", min_length=1, max_length=40)
    check: Literal["http", "https", "tcp"] = "http"
    host: str = Field("127.0.0.1", pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,252}$|^::1$")
    port: int = Field(ge=1, le=65535)
    path: str = Field("/", pattern=r"^/[!-~]*$", max_length=200)
    link: str = Field("auto", max_length=300)

    @field_validator("link")
    @classmethod
    def only_web_addresses(cls, link: str) -> str:
        if link not in ("auto", "none"):
            parts = urlsplit(link)
            if parts.scheme not in ("http", "https") or not parts.netloc:
                raise ValueError("must be auto, none, or an address that starts with http:// or https://")
        return link


class Service(ServiceEntry):
    status: Literal["running", "unhealthy", "stopped", "unknown"] = "unknown"
    response_ms: float | None = None
    checked: float | None = None


class Container(BaseModel):
    id: str
    name: str
    image: str
    state: str
    status: str
    created: float
    ports: list[str]
    cpu_percent: float | None = None
    memory_used: int | None = None
    memory_limit: int | None = None


class Event(BaseModel):
    id: int
    time: float
    severity: Literal["INFO", "WARN", "ERROR"]
    source: str
    message: str
