"""Shows the files of one folder. Nothing is ever changed, and nothing outside of it can be opened."""
from __future__ import annotations

import os
import stat
from pathlib import Path

MOST = 2000
PREVIEW = 100_000


class Files:
    def __init__(self, root: Path):
        self.root = Path(os.path.realpath(root))

    def find(self, path: str) -> Path:
        """The real place, after following every link. That is what has to be inside."""
        if "\0" in path:
            raise FileNotFoundError(path)
        target = Path(os.path.realpath(self.root / path.lstrip("/\\")))
        if target != self.root and self.root not in target.parents:
            raise PermissionError(path)
        return target

    def _name(self, target: Path) -> str:
        name = target.relative_to(self.root).as_posix()
        return "" if name == "." else name

    def folder(self, path: str) -> dict:
        target = self.find(path)
        items = []
        with os.scandir(target) as entries:
            for entry in entries:
                try:
                    self.find(entry.path[len(str(self.root)):])
                    info = entry.stat()
                except OSError:  # a link that leads nowhere or outside, or a file that is gone again
                    items.append({"name": entry.name, "path": None, "kind": "locked", "size": None, "changed": None})
                    continue
                kind = "folder" if stat.S_ISDIR(info.st_mode) else "file" if stat.S_ISREG(info.st_mode) else "locked"
                items.append({"name": entry.name, "kind": kind, "changed": info.st_mtime,
                              "path": None if kind == "locked" else self._name(target / entry.name),
                              "size": info.st_size if kind == "file" else None})
        items.sort(key=lambda item: (item["kind"] != "folder", item["name"].lower()))
        return {"root": self.root.name or str(self.root), "path": self._name(target), "items": items[:MOST], "more": max(0, len(items) - MOST)}

    def file(self, path: str) -> Path:
        target = self.find(path)
        if not stat.S_ISREG(target.stat().st_mode):  # reading a pipe or a device could take for ever
            raise FileNotFoundError(path)
        return target

    def preview(self, path: str) -> dict:
        target = self.file(path)
        with open(target, "rb") as file:
            data = file.read(PREVIEW)
        size = target.stat().st_size
        text = None if b"\0" in data[:8000] else data.decode("utf-8", errors="replace")
        return {"name": target.name, "path": self._name(target), "size": size, "text": text, "cut": text is not None and size > PREVIEW}
