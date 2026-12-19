"""Tests for storing original files."""

import hashlib
from pathlib import Path

from errata.cli import main


def test_add_stores_original_under_its_digest(tmp_path: Path) -> None:
    original = tmp_path / "report.PDF"
    original.write_bytes(b"synthetic document")
    main(["add", str(original), str(tmp_path)])

    checksum = hashlib.sha256(b"synthetic document").hexdigest()
    stored = tmp_path / "sources" / checksum[:2] / f"{checksum}.pdf"
    assert stored.read_bytes() == original.read_bytes()
