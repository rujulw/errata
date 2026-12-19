"""Tests for storing original files."""

import hashlib
import stat
from pathlib import Path

from errata.cli import main


def test_add_stores_original_under_its_digest(tmp_path: Path) -> None:
    original = tmp_path / "report.PDF"
    original.write_bytes(b"synthetic document")
    main(["add", str(original), str(tmp_path)])

    checksum = hashlib.sha256(b"synthetic document").hexdigest()
    stored = tmp_path / "sources" / checksum[:2] / f"{checksum}.pdf"
    assert stored.read_bytes() == original.read_bytes()


def test_add_keeps_stored_original_read_only_on_duplicate(tmp_path: Path) -> None:
    original = tmp_path / "report.pdf"
    contents = b"synthetic original"
    original.write_bytes(contents)

    main(["add", str(original), str(tmp_path)])
    checksum = hashlib.sha256(contents).hexdigest()
    stored = tmp_path / "sources" / checksum[:2] / f"{checksum}.pdf"
    assert stat.S_IMODE(stored.stat().st_mode) == 0o444

    main(["add", str(original), str(tmp_path)])
    assert stored.read_bytes() == contents
    assert stat.S_IMODE(stored.stat().st_mode) == 0o444
    assert list((tmp_path / "sources").rglob("*.pdf")) == [stored]

    original.write_bytes(b"revised input")
    assert stored.read_bytes() == contents
