"""The admin key. Without one on the server, everything that needs it stays locked."""
from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Request

LOCKED = "This is locked, because the server has no admin key. Set ADMIN_API_KEY and restart it."
WRONG = "The admin key is missing or wrong."


def require_key(request: Request, x_api_key: str | None = Header(None)) -> None:
    monitor = request.app.state.monitor
    key = monitor.settings.admin_key
    if key is None:
        raise HTTPException(403, LOCKED)
    if x_api_key and hmac.compare_digest(x_api_key.encode(), key.encode()):
        return
    if x_api_key:
        client = request.client.host if request.client else "somebody"
        monitor.events.add("WARN", "access", f"Wrong admin key from {client}")
    raise HTTPException(401, WRONG)
