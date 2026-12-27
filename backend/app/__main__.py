"""python -m app"""
import logging
import sys

import uvicorn

from app import __version__
from app.core.config import ConfigError, load
from app.main import create_app


WRONG_SETTINGS = 78  # EX_CONFIG. Tells systemd that another try does not help.


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    log = logging.getLogger("vnavhomelab")
    try:
        settings = load()
    except ConfigError as error:
        log.error("vnavhomelab cannot start. %s", error)
        sys.exit(WRONG_SETTINGS)
    log.info("vnavhomelab %s on http://%s:%d", __version__, "localhost" if settings.host == "0.0.0.0" else settings.host, settings.port)
    if settings.admin_key is None:
        log.info("No ADMIN_API_KEY is set: actions, files, commands and settings are locked.")
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="warning", server_header=False, timeout_graceful_shutdown=5)


if __name__ == "__main__":
    main()
