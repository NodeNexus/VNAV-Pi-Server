"""Puts the API, the live connection and the web page together."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.api.routes import router as api
from app.api.websocket import router as live
from app.core.config import Settings, load
from app.services.monitor import Monitor

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await app.state.monitor.start()
        yield
        await app.state.monitor.stop()

    app = FastAPI(title="vnavhomelab", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.state.monitor = Monitor(settings)

    @app.middleware("http")
    async def headers(request, call_next):
        answer = await call_next(request)
        answer.headers.update(HEADERS)
        kept = request.url.path.startswith("/assets/") and answer.status_code == 200  # their names change with their content
        answer.headers["Cache-Control"] = "public, max-age=31536000, immutable" if kept else "no-cache"
        return answer

    app.include_router(api)
    app.include_router(live)
    if (settings.web_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=settings.web_dir, html=True))
    else:
        @app.get("/")
        def not_built() -> PlainTextResponse:
            return PlainTextResponse("The web page is not built yet. In the folder frontend: npm ci && npm run build\n", 503)
    return app
