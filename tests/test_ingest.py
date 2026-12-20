"""Tests for content hashing and the first ingest decision."""

import hashlib
import os
import shutil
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


def test_ingest_skips_a_renamed_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "document.txt"
    source.write_bytes(b"synthetic document")
    first = ingest.ingest_file(source, tmp_path)
    assert first.stored_path is not None

    database = tmp_path / "index" / "metadata.sqlite3"
    with sqlite3.connect(database) as connection:
        original_rows = connection.execute("SELECT * FROM documents").fetchall()
    assert len(original_rows) == 1

    renamed_copy = tmp_path / "renamed.txt"
    shutil.copyfile(source, renamed_copy)

    def fail_if_stored_again(_source: Path, _sources: Path) -> Path:
        raise AssertionError("renamed duplicate must not call store_original")

    monkeypatch.setattr(ingest, "store_original", fail_if_stored_again)
    assert ingest.ingest_file(renamed_copy, tmp_path) == ingest.IngestResult(
        "duplicate", first.doc_hash, first.stored_path
    )
    assert list((tmp_path / "sources").rglob("*.txt")) == [first.stored_path]
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT * FROM documents").fetchall() == original_rows


def test_ingest_skips_an_identical_atomic_resave(tmp_path: Path) -> None:
    source = tmp_path / "document.txt"
    contents = b"synthetic document"
    source.write_bytes(contents)
    first = ingest.ingest_file(source, tmp_path)
    assert first.stored_path is not None

    database = tmp_path / "index" / "metadata.sqlite3"
    with sqlite3.connect(database) as connection:
        original_rows = connection.execute("SELECT * FROM documents").fetchall()
    assert len(original_rows) == 1

    previous_mtime = source.stat().st_mtime_ns
    replacement = tmp_path / "replacement.tmp"
    replacement.write_bytes(contents)
    replacement.replace(source)
    later_mtime = previous_mtime + 1_000_000_000
    os.utime(source, ns=(later_mtime, later_mtime))
    assert source.stat().st_mtime_ns != previous_mtime

    assert ingest.ingest_file(source, tmp_path) == ingest.IngestResult(
        "duplicate", first.doc_hash, first.stored_path
    )
    assert list((tmp_path / "sources").rglob("*.txt")) == [first.stored_path]
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT * FROM documents").fetchall() == original_rows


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
