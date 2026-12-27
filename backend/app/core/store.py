"""Small JSON files for what has to survive a restart."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

log = logging.getLogger("vnavhomelab")


class JsonFile:
    """Is replaced in one step, so a power cut never leaves half a file."""

    def __init__(self, path: Path):
        self.path = path

    def read(self) -> Any:
        """The content, or None if there is no file yet or it is damaged."""
        try:
            return json.loads(self.path.read_text("utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            log.warning("%s cannot be read and is ignored: %s", self.path, error)
            return None

    def write(self, value: Any) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_name(self.path.name + ".new")
        with open(new, "w", encoding="utf-8") as file:
            json.dump(value, file, indent=2, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, self.path)
