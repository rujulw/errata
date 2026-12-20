"""Command-line entry point for errata."""

import argparse
import logging
import queue
import threading
from pathlib import Path

from errata.extraction import extract_chunks
from errata.incremental import ChunkIndex
from errata.init import initialize
from errata.sources import store_original
from errata.watcher import FolderWatcher


def main(argv: list[str] | None = None) -> None:
    """Run an errata command."""
    parser = argparse.ArgumentParser(prog="errata")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="create local vaults and sources")
    init.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    add = commands.add_parser("add", help="store an original in sources")
    add.add_argument("file", type=Path)
    add.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    watch = commands.add_parser("watch", help="queue source folder changes")
    watch.add_argument("directory", nargs="?", type=Path, default=Path.cwd())
    watch.add_argument("--folder", action="append", type=Path, dest="folders")
    watch.add_argument("--interval", type=float, default=1.0)

    args = parser.parse_args(argv)
    if args.command == "init":
        initialize(args.directory)
        print(f"Initialized errata at {args.directory.resolve()}")
    elif args.command == "add":
        stored = store_original(args.file, args.directory / "sources")
        print(stored.resolve())
    elif args.command == "watch":
        root: Path = args.directory.resolve()
        configured: list[Path] | None = args.folders
        folders = (
            [root / folder for folder in configured]
            if configured
            else [root / "sources"]
        )
        watcher = FolderWatcher(folders, interval=args.interval)
        index = ChunkIndex(root / "index" / "metadata.sqlite3")
        stop = threading.Event()
        worker = threading.Thread(target=watcher.run, args=(stop,), daemon=True)
        worker.start()
        try:
            while True:
                try:
                    change = watcher.changes.get(timeout=0.2)
                except queue.Empty:
                    continue
                try:
                    chunks = (
                        extract_chunks(change.path)
                        if change.kind != "deleted"
                        else None
                    )
                    result = index.apply_change(change, chunks)
                except Exception:
                    logging.exception("cannot ingest source: %s", change.path)
                    continue
                print(
                    f"{change.kind}\t{change.path}\t"
                    f"{len(result.changed)} changed\t{len(result.retired)} retired",
                    flush=True,
                )
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            worker.join()
            index.close()
