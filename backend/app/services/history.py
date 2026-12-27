"""The past of the values, in memory: fine steps for minutes, coarse steps for a day."""
from __future__ import annotations

from collections import deque

from app.schemas.telemetry import Reading

FIELDS = ("cpu", "memory", "temperature", "disk_read", "disk_write", "download", "upload")
RANGES = {"15m": (15 * 60, 5), "1h": (60 * 60, 15), "24h": (24 * 60 * 60, 300)}  # length and step in seconds


class Series:
    """One point per step: the average of what was measured in it."""

    def __init__(self, length: int, step: int):
        self.length, self.step = length, step
        self._points: deque[tuple[int, dict[str, list[float]]]] = deque()

    def add(self, time: float, values: dict[str, float | None]) -> None:
        start = int(time // self.step * self.step)
        if not self._points or self._points[-1][0] < start:
            self._points.append((start, {name: [0.0, 0] for name in FIELDS}))
        elif self._points[-1][0] > start:  # the clock was set back
            self._points.clear()
            return self.add(time, values)
        for name, value in values.items():
            if value is not None:
                total = self._points[-1][1][name]
                total[0] += value
                total[1] += 1
        while self._points[0][0] <= start - self.length:
            self._points.popleft()

    def points(self) -> list[dict[str, float | None]]:
        return [{"time": start, **{name: round(total / count, 1) if count else None for name, (total, count) in sums.items()}}
                for start, sums in list(self._points)]


class History:
    def __init__(self) -> None:
        self._series = {name: Series(*size) for name, size in RANGES.items()}

    def add(self, reading: Reading) -> None:
        values = {
            "cpu": reading.cpu.percent,
            "memory": reading.memory.percent,
            "temperature": reading.temperature.celsius if reading.temperature else None,
            "disk_read": reading.disk_read,
            "disk_write": reading.disk_write,
            "download": reading.network.download,
            "upload": reading.network.upload,
        }
        for series in self._series.values():
            series.add(reading.time, values)

    def get(self, name: str) -> dict:
        series = self._series[name]
        return {"range": name, "step_seconds": series.step, "length_seconds": series.length, "points": series.points()}
