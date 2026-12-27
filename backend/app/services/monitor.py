"""Holds everything together: one loop measures, a second one looks after programs and containers."""
from __future__ import annotations

import asyncio
import logging
import time

from app.core.config import Settings
from app.core.store import JsonFile
from app.schemas.telemetry import Container, Count, Reading, Service, Snapshot
from app.services.docker_service import Docker, DockerError
from app.services.events import EventLog
from app.services.file_service import Files
from app.services.health_checker import ServiceList, discover
from app.services.history import History
from app.services.telemetry import Telemetry

log = logging.getLogger("vnavhomelab")

SHORTEST, LONGEST, USUAL = 1.0, 10.0, 2.0  # seconds between two measurements
CHECK_EVERY = 15.0
COOL_AGAIN = 75.0


class Monitor:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.events = EventLog()
        self.history = History()
        self.docker = Docker(settings.docker_host)
        self.files = Files(settings.files_root) if settings.files_root else None
        self.services = ServiceList(JsonFile(settings.data_dir / "services.json"))
        self.snapshot: Snapshot | None = None
        self._telemetry = Telemetry(settings.host_root)
        self._preferences = JsonFile(settings.data_dir / "settings.json")
        saved = self._preferences.read()
        interval = saved.get("sampling_interval") if isinstance(saved, dict) else None
        self.interval = min(LONGEST, max(SHORTEST, float(interval))) if isinstance(interval, (int, float)) else USUAL
        self._containers: dict[str, Container] | None = None
        self._docker_problem: str | None = None
        self._hot = False
        self._power: set[str] = set()
        self._new = asyncio.Condition()
        self._checking = asyncio.Lock()
        self._checked = 0.0
        self._tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        self.events.add("INFO", "dashboard", "The dashboard has started")
        if self.services.problem:
            self.events.add("ERROR", "services", self.services.problem)
        self._tasks = [asyncio.create_task(self._measure_forever()), asyncio.create_task(self._look_forever())]

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    # ---------- measuring ----------
    async def _measure_forever(self) -> None:
        await asyncio.to_thread(self._telemetry.read)  # rates need two looks, so the first one is not shown
        await asyncio.sleep(SHORTEST)
        while True:
            started = time.monotonic()
            try:
                self._take(await asyncio.to_thread(self._telemetry.read))
            except Exception:
                log.exception("The values could not be read")
            async with self._new:
                self._new.notify_all()
            await asyncio.sleep(max(0.2, self.interval - (time.monotonic() - started)))

    def _take(self, reading: Reading) -> None:
        self.history.add(reading)
        self._notice(reading)
        states = self.services.all()
        containers = self._containers
        self.snapshot = Snapshot(
            **dict(reading), name=self.settings.name,
            services=Count(running=sum(s.status == "running" for s in states), total=len(states)),
            containers=None if containers is None else Count(running=sum(c.state == "running" for c in containers.values()), total=len(containers)),
        )

    def _notice(self, reading: Reading) -> None:
        if reading.temperature:
            celsius = reading.temperature.celsius
            if reading.temperature.status == "hot" and not self._hot:
                self._hot = True
                self.events.add("WARN", "temperature", f"The processor is at {celsius:.0f} °C. A Raspberry Pi slows down from 80 °C.")
            elif self._hot and celsius < COOL_AGAIN:
                self._hot = False
                self.events.add("INFO", "temperature", f"The processor has cooled down to {celsius:.0f} °C.")
        if reading.power:
            now = set(reading.power.now)
            for problem in sorted(now - self._power):
                self.events.add("WARN", "power", problem)
            for problem in sorted(self._power - now):
                self.events.add("INFO", "power", f"No longer: {problem[0].lower()}{problem[1:]}")
            self._power = now

    async def next_snapshot(self) -> Snapshot | None:
        async with self._new:
            await self._new.wait()
        return self.snapshot

    # ---------- programs and containers ----------
    async def _look_forever(self) -> None:
        while True:
            try:
                if self.services.entries is None:
                    await self._first_list()
                await asyncio.gather(self.check_services(), asyncio.to_thread(self._look_at_docker))
            except Exception:
                log.exception("Looking at the services failed")
            await asyncio.sleep(CHECK_EVERY)

    async def _first_list(self) -> None:
        found = await asyncio.to_thread(discover)
        if self.services.entries is not None:  # somebody saved a list in the meantime
            return
        try:
            self.services.save(found)
        except OSError as error:
            self.services.entries = found
            self.events.add("ERROR", "services", f"The list cannot be saved: {error.strerror}")
        names = ", ".join(entry.name for entry in found)
        self.events.add("INFO", "services", f"First start: found {names}" if found else "First start: none of the known programs answers on this device")

    async def check_services(self, at_least_every: float = 0.0) -> None:
        async with self._checking:
            if time.monotonic() - self._checked < at_least_every:
                return
            for before, now in await asyncio.to_thread(self.services.check):
                self._report(before, now)
            self._checked = time.monotonic()

    def _report(self, before: Service | None, now: Service) -> None:
        if now.status == "running":
            if before:
                self.events.add("INFO", "services", f"{now.name} answers again")
        elif now.status == "unhealthy":
            self.events.add("WARN", "services", f"{now.name} answers with an error")
        else:
            self.events.add("WARN", "services", f"{now.name} does not answer")

    def _look_at_docker(self) -> None:
        try:
            now = {container.id: container for container in self.docker.containers()}
        except DockerError as error:
            if self._containers is not None:
                self.events.add("WARN", "docker", str(error))
            self._containers, self._docker_problem = None, str(error)
            return
        before, self._containers, self._docker_problem = self._containers, now, None
        if before is None:
            return
        for id, container in now.items():
            old = before.get(id)
            if old is None:
                self.events.add("INFO", "docker", f"New container: {container.name} ({container.state})")
            elif old.state != container.state:
                calm = container.state == "running" or "(0)" in container.status
                self.events.add("INFO" if calm else "WARN", "docker", f"{container.name}: {old.state} → {container.status}")
        for id in before.keys() - now.keys():
            self.events.add("INFO", "docker", f"{before[id].name} was removed")

    async def look_at_docker(self) -> None:
        await asyncio.to_thread(self._look_at_docker)

    # ---------- preferences ----------
    def set_interval(self, seconds: float) -> None:
        self._preferences.write({"sampling_interval": seconds})
        self.interval = seconds
