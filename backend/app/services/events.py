"""What happened: only things this program has really seen or done."""
from __future__ import annotations

import time
from collections import deque
from threading import Lock

from app.schemas.telemetry import Event

REPEAT_AFTER = 60.0


class EventLog:
    def __init__(self, size: int = 500):
        self._events: deque[Event] = deque(maxlen=size)
        self._lock = Lock()
        self._next = 1

    def add(self, severity: str, source: str, message: str) -> None:
        now = time.time()
        with self._lock:
            for event in reversed(self._events):  # the same thing again and again would push out everything else
                if now - event.time > REPEAT_AFTER:
                    break
                if (event.severity, event.source, event.message) == (severity, source, message):
                    return
            self._events.append(Event(id=self._next, time=now, severity=severity, source=source, message=message))
            self._next += 1

    def newest(self, limit: int = 50, severity: str | None = None, source: str | None = None, search: str | None = None) -> list[Event]:
        with self._lock:
            events = list(self._events)
        wanted = (search or "").lower()
        found = [event for event in reversed(events)
                 if (not severity or event.severity == severity) and (not source or event.source == source)
                 and (not wanted or wanted in event.message.lower() or wanted in event.source)]
        return found[:limit]

    def sources(self) -> list[str]:
        with self._lock:
            return sorted({event.source for event in self._events})
