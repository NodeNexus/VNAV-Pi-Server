"""Settings from environment variables. Nothing secret has a default value."""
from __future__ import annotations

import os
import socket
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
SHORTEST_KEY = 16


class ConfigError(Exception):
    """A setting is wrong. The text says which one and what is allowed."""


@dataclass(frozen=True)
class Settings:
    name: str = "vnavhomelab"
    host: str = "0.0.0.0"
    port: int = 3050
    admin_key: str | None = None
    files_root: Path | None = None
    data_dir: Path = BACKEND / "data"
    web_dir: Path = BACKEND.parent / "frontend" / "dist"
    docker_host: str = "unix:///var/run/docker.sock"
    host_root: Path = Path("/")


def load(env: Mapping[str, str] = os.environ) -> Settings:
    def text(name: str) -> str | None:
        return env.get(name, "").strip() or None

    port = text("PORT") or "3050"
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        raise ConfigError(f"PORT must be a number from 1 to 65535, not {port!r}.")

    key = text("ADMIN_API_KEY")
    if key and len(key) < SHORTEST_KEY:
        raise ConfigError(f"ADMIN_API_KEY must have at least {SHORTEST_KEY} characters. "
                          "A good one: python3 -c 'import secrets; print(secrets.token_urlsafe(24))'")
    if key and not key.isascii():
        raise ConfigError("ADMIN_API_KEY may only contain letters, digits and signs without accents.")

    root = text("ALLOWED_ROOT_PATH")
    files_root = None
    if root:
        files_root = Path(os.path.realpath(root))
        if not (os.path.isdir(files_root) and os.access(files_root, os.R_OK | os.X_OK)):
            raise ConfigError(f"ALLOWED_ROOT_PATH is not a folder that this service can open: {root}")

    return Settings(
        name=text("HOMELAB_HOSTNAME") or socket.gethostname(),
        host=text("HOST") or Settings.host,
        port=int(port),
        admin_key=key,
        files_root=files_root,
        data_dir=Path(text("DATA_DIR") or Settings.data_dir),
        web_dir=Path(text("WEB_DIR") or Settings.web_dir),
        docker_host=text("DOCKER_HOST") or Settings.docker_host,
        host_root=Path(text("HOST_ROOT") or Settings.host_root),
    )
