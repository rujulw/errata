"""Tests for content hashing and the first ingest decision."""

import hashlib
from pathlib import Path

import pytest

from errata import ingest


def test_ingest_skips_an_unchanged_file_before_storing_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "document.txt"
    source.write_bytes(b"synthetic document")

    first = ingest.ingest_file(source, tmp_path)
    assert first.status == "stored"
    assert first.doc_hash == hashlib.sha256(b"synthetic document").hexdigest()
    assert first.stored_path is not None
    assert first.stored_path.read_bytes() == b"synthetic document"

    def fail_if_stored_again(_source: Path, _sources: Path) -> Path:
        raise AssertionError("duplicate must not call store_original")

    monkeypatch.setattr(ingest, "store_original", fail_if_stored_again)
    second = ingest.ingest_file(source, tmp_path)
    assert second.status == "duplicate"
    assert second.doc_hash == first.doc_hash
    assert second.stored_path == first.stored_path


@pytest.mark.parametrize("vault", ["library", "private"])
def test_ingest_skips_vault_templates(tmp_path: Path, vault: str) -> None:
    template = tmp_path / vault / "templates" / "note.md"
    template.parent.mkdir(parents=True)
    template.write_text("# Synthetic template\n", encoding="utf-8")

    assert ingest.ingest_file(template, tmp_path) == ingest.IngestResult(
        "template", None, None
    )
    assert not (tmp_path / "sources").exists()
