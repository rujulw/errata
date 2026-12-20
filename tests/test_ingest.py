"""Tests for content hashing and the first ingest decision."""

import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from errata import ingest
from errata.cli import main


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
    assert not (tmp_path / "index").exists()


def test_ingest_records_document_metadata_once(tmp_path: Path) -> None:
    source = tmp_path / "document.txt"
    source.write_bytes(b"synthetic document")

    first = ingest.ingest_file(source, tmp_path)
    assert first.stored_path is not None
    database = tmp_path / "index" / "metadata.sqlite3"
    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT hash, path, file_type, size_bytes, ingested_at FROM documents"
        ).fetchone()
    assert row is not None
    assert row[:4] == (
        first.doc_hash,
        first.stored_path.relative_to(tmp_path).as_posix(),
        "text/plain",
        len(b"synthetic document"),
    )
    assert datetime.fromisoformat(row[4]).tzinfo is not None

    assert ingest.ingest_file(source, tmp_path).status == "duplicate"
    with sqlite3.connect(database) as connection:
        rows = connection.execute("SELECT ingested_at FROM documents").fetchall()
    assert rows == [(row[4],)]


def test_home_setting_keeps_data_outside_working_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    home = tmp_path / "data"
    source = tmp_path / "document.txt"
    source.write_bytes(b"synthetic document")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("ERRATA_HOME", str(home))

    main(["add", str(source)])

    assert (home / "index" / "metadata.sqlite3").is_file()
    assert (home / "sources").is_dir()

    override = tmp_path / "override"
    main(["--home", str(override), "add", str(source)])
    assert (override / "index" / "metadata.sqlite3").is_file()
    assert (override / "sources").is_dir()
    assert list(repo.iterdir()) == []
