"""The API. Looking is open to everyone who can reach the page, everything else needs the admin key."""
from __future__ import annotations

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from app import __version__
from app.core.auth import require_key
from app.schemas.telemetry import Container, Event, Service, ServiceEntry, Snapshot
from app.services import terminal_service
from app.services.docker_service import DockerError, UnknownContainer
from app.services.file_service import Files
from app.services.health_checker import MOST, DuplicateId, discover
from app.services.history import RANGES
from app.services.monitor import LONGEST, SHORTEST, Monitor

router = APIRouter(prefix="/api")


def monitor_of(request: Request) -> Monitor:
    return request.app.state.monitor


Home = Annotated[Monitor, Depends(monitor_of)]
with_key = [Depends(require_key)]


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@router.get("/key", dependencies=with_key, status_code=204)
def check_key() -> Response:
    """Lets the page find out whether a key is right."""
    return Response(status_code=204)


# ---------- values ----------
@router.get("/summary")
def summary(home: Home) -> Snapshot:
    if home.snapshot is None:
        raise HTTPException(503, "The first measurement is not ready yet. Try again in a second.", headers={"Retry-After": "1"})
    return home.snapshot


@router.get("/history")
def history(home: Home, range: Literal[tuple(RANGES)] = "15m") -> dict:
    return home.history.get(range)


@router.get("/events")
def events(home: Home, limit: Annotated[int, Query(ge=1, le=500)] = 50, severity: Literal["INFO", "WARN", "ERROR"] | None = None,
           source: str | None = None, search: str | None = None) -> dict[str, list[Event] | list[str]]:
    return {"events": home.events.newest(limit, severity, source, search), "sources": home.events.sources()}


# ---------- services ----------
@router.get("/services")
def services(home: Home) -> list[Service]:
    return home.services.all()


@router.post("/services/check")
async def check_services(home: Home) -> list[Service]:
    await home.check_services(at_least_every=2)
    return home.services.all()


@router.get("/services/found", dependencies=with_key)
def found_services(home: Home) -> list[ServiceEntry]:
    entries = home.services.entries or []
    taken = {entry.id for entry in entries}
    return [entry for entry in discover((entry.host, entry.port) for entry in entries) if entry.id not in taken]


@router.put("/services", dependencies=with_key)
async def save_services(home: Home, entries: Annotated[list[ServiceEntry], Field(max_length=MOST)]) -> list[Service]:
    try:
        home.services.save(entries)
    except DuplicateId as error:
        raise HTTPException(422, str(error)) from None
    except OSError as error:
        raise HTTPException(500, f"The list cannot be saved: {error.strerror}") from None
    home.events.add("INFO", "services", f"The list of services was changed ({len(entries)} entries)")
    await home.check_services()
    return home.services.all()


# ---------- containers ----------
class Containers(BaseModel):
    available: bool
    problem: str | None = None
    containers: list[Container] = []


@router.get("/containers")
def containers(home: Home) -> Containers:
    try:
        return Containers(available=True, containers=home.docker.containers(with_stats=True))
    except DockerError as error:
        return Containers(available=False, problem=str(error))


def docker_says(error: DockerError) -> HTTPException:
    return HTTPException(404 if isinstance(error, UnknownContainer) else 502, str(error))


@router.post("/containers/{container}/{action}", dependencies=with_key)
async def container_action(home: Home, container: str, action: Literal["start", "stop", "restart"]) -> dict:
    try:
        message = await asyncio.to_thread(home.docker.act, container, action)
    except DockerError as error:
        raise docker_says(error) from None
    home.events.add("INFO", "dashboard", f"{message} from this page")
    await home.look_at_docker()
    return {"message": message}


@router.get("/containers/{container}/logs", dependencies=with_key)
def container_logs(home: Home, container: str, lines: Annotated[int, Query(ge=1, le=2000)] = 200) -> PlainTextResponse:
    try:
        return PlainTextResponse(home.docker.logs(container, lines))
    except DockerError as error:
        raise docker_says(error) from None


# ---------- commands ----------
@router.get("/commands")
def commands() -> list[dict]:
    return terminal_service.listing()


@router.post("/commands/{name}", dependencies=with_key)
def run_command(home: Home, name: str) -> dict:
    command = terminal_service.COMMANDS.get(name)
    if command is None:
        raise HTTPException(404, "There is no such command.")
    home.events.add("INFO", "dashboard", f"Command: {' '.join(command.line)}")
    return terminal_service.run(command)


# ---------- files ----------
def files_of(home: Home) -> Files:
    if home.files is None:
        raise HTTPException(404, "No folder is shared. Set ALLOWED_ROOT_PATH to one and restart the server.")
    return home.files


Shared = Annotated[Files, Depends(files_of)]


def open_or_explain(action, path: str):
    try:
        return action(path)
    except PermissionError:
        raise HTTPException(403, "This cannot be opened: it is outside the shared folder, or the service has no right to read it.") from None
    except (FileNotFoundError, NotADirectoryError):
        raise HTTPException(404, "This does not exist (any more).") from None


@router.get("/files", dependencies=with_key)
def folder(files: Shared, path: str = "") -> dict:
    return open_or_explain(files.folder, path)


@router.get("/files/preview", dependencies=with_key)
def preview(files: Shared, path: str) -> dict:
    return open_or_explain(files.preview, path)


@router.get("/files/download", dependencies=with_key)
def download(files: Shared, path: str) -> FileResponse:
    target = open_or_explain(files.file, path)
    return FileResponse(target, filename=target.name, media_type="application/octet-stream")


# ---------- settings ----------
class Preferences(BaseModel):
    sampling_interval: float = Field(ge=SHORTEST, le=LONGEST)


@router.get("/settings")
def settings(home: Home) -> dict:
    return {"version": __version__, "name": home.settings.name, "sampling_interval": home.interval, "shortest": SHORTEST, "longest": LONGEST,
            "key_set": home.settings.admin_key is not None, "files_shared": home.files is not None}


@router.put("/settings", dependencies=with_key)
def save_settings(home: Home, wanted: Preferences) -> dict:
    try:
        home.set_interval(wanted.sampling_interval)
    except OSError as error:
        raise HTTPException(500, f"The settings cannot be saved: {error.strerror}") from None
    home.events.add("INFO", "dashboard", f"Measures every {wanted.sampling_interval:g} seconds now")
    return settings(home)
