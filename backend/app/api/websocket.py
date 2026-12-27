"""Sends every new measurement to the open pages."""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()


def from_this_page(socket: WebSocket) -> bool:
    """Browsers let any website open a WebSocket to any address, but they say which website it is."""
    origin = socket.headers.get("origin")
    return origin is None or urlsplit(origin).netloc == socket.headers.get("host")


@router.websocket("/ws/telemetry")
async def telemetry(socket: WebSocket) -> None:
    if not from_this_page(socket):
        await socket.close(code=1008)
        return
    await socket.accept()
    monitor = socket.app.state.monitor
    snapshot = monitor.snapshot
    try:
        while True:
            if snapshot:
                await socket.send_text(snapshot.model_dump_json())
            snapshot = await monitor.next_snapshot()
    except (WebSocketDisconnect, RuntimeError):  # the page was closed
        pass
