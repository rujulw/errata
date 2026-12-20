"""Tests for source folder change discovery."""

import threading
from pathlib import Path

from errata.watcher import FileChange, FolderWatcher


def test_scan_queues_initial_nested_files_and_subsequent_changes(
    tmp_path: Path,
) -> None:
    sources = tmp_path / "sources"
    nested = sources / "nested"
    nested.mkdir(parents=True)
    document = nested / "report.pdf"
    document.write_bytes(b"first")
    ignored = sources / "image.png"
    ignored.write_bytes(b"image")
    watcher = FolderWatcher([sources])

    watcher.scan()
    assert watcher.changes.get_nowait() == FileChange(document, "created")
    assert watcher.changes.empty()

    watcher.scan()
    assert watcher.changes.empty()

    document.write_bytes(b"changed document")
    watcher.scan()
    assert watcher.changes.get_nowait() == FileChange(document, "modified")

    document.unlink()
    watcher.scan()
    assert watcher.changes.get_nowait() == FileChange(document, "deleted")
    assert watcher.changes.empty()


def test_watcher_continues_after_malformed_file(tmp_path: Path) -> None:
    first = tmp_path / "broken.md"
    first.write_bytes(b"\xff\xfe\x00")
    watcher = FolderWatcher([tmp_path], interval=0.01)
    stop = threading.Event()
    worker = threading.Thread(target=watcher.run, args=(stop,))
    worker.start()
    try:
        assert watcher.changes.get(timeout=2) == FileChange(first, "created")
        second = tmp_path / "valid.txt"
        second.write_text("valid", encoding="utf-8")
        assert watcher.changes.get(timeout=2) == FileChange(second, "created")
    finally:
        stop.set()
        worker.join(timeout=2)
    assert not worker.is_alive()


def test_scan_accepts_multiple_configured_folders(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    one = first / "one.docx"
    two = second / "two.pptx"
    one.write_bytes(b"one")
    two.write_bytes(b"two")

    watcher = FolderWatcher([first, second])
    watcher.scan()
    queued = {watcher.changes.get_nowait(), watcher.changes.get_nowait()}
    assert queued == {FileChange(one, "created"), FileChange(two, "created")}
    assert watcher.changes.empty()
