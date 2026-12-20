"""Poll source folders and queue file changes for ingestion."""

import logging
import os
import queue
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ChangeKind = Literal["created", "modified", "deleted"]
SUPPORTED_SUFFIXES = frozenset({".pdf", ".docx", ".pptx", ".md", ".txt"})


@dataclass(frozen=True)
class FileChange:
    """One changed file beneath a watched folder."""

    path: Path
    kind: ChangeKind


class FolderWatcher:
    """Maintain a file snapshot and put changes on a thread-safe queue."""

    def __init__(self, folders: list[Path], interval: float = 1.0) -> None:
        if not folders:
            raise ValueError("at least one folder is required")
        if interval <= 0:
            raise ValueError("interval must be positive")
        self.folders = tuple(folder.resolve() for folder in folders)
        self.interval = interval
        self.changes: queue.Queue[FileChange] = queue.Queue()
        self._snapshot: dict[Path, tuple[int, int]] = {}

    def scan(self) -> None:
        """Queue supported files added, changed, or removed since the last scan."""
        current: dict[Path, tuple[int, int]] = {}
        failed_directories: set[Path] = set()

        def record_walk_error(error: OSError) -> None:
            logging.warning("source scan: %s", error)
            if error.filename is not None:
                failed_directories.add(Path(error.filename))

        for folder in self.folders:
            if not folder.is_dir():
                logging.warning("source folder is unavailable: %s", folder)
                continue
            for parent, directories, filenames in os.walk(
                folder, onerror=record_walk_error
            ):
                directories[:] = sorted(
                    name
                    for name in directories
                    if not (Path(parent) / name).is_symlink()
                )
                for name in sorted(filenames):
                    path = Path(parent) / name
                    if (
                        path.suffix.lower() not in SUPPORTED_SUFFIXES
                        or path.is_symlink()
                    ):
                        continue
                    try:
                        stat = path.stat()
                    except OSError as error:
                        logging.warning("cannot stat source %s: %s", path, error)
                        if path in self._snapshot:
                            current[path] = self._snapshot[path]
                        continue
                    if path.is_file():
                        current[path] = (stat.st_mtime_ns, stat.st_size)

        for path, signature in self._snapshot.items():
            if any(path.is_relative_to(folder) for folder in failed_directories):
                current[path] = signature

        for path, signature in sorted(current.items()):
            previous = self._snapshot.get(path)
            if previous is None:
                self.changes.put(FileChange(path, "created"))
            elif previous != signature:
                self.changes.put(FileChange(path, "modified"))
        for path in sorted(self._snapshot.keys() - current.keys()):
            self.changes.put(FileChange(path, "deleted"))
        self._snapshot = current

    def run(self, stop: threading.Event) -> None:
        """Scan until stopped, isolating a failed scan from later scans."""
        while not stop.is_set():
            try:
                self.scan()
            except OSError:
                logging.exception("source scan failed")
            stop.wait(self.interval)
