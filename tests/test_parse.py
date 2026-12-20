"""Tests for converting stored originals into library notes."""

import hashlib
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from docling_core.types.doc.base import BoundingBox, Size
from docling_core.types.doc.common.reference import ProvenanceItem
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel, GroupLabel

from errata import parse
from errata.ingest import ingest_file
from errata.note_schema import validate_note


def _two_page_document() -> DoclingDocument:
    document = DoclingDocument(name="synthetic")
    for page_no in (1, 2):
        document.add_page(page_no=page_no, size=Size(width=100, height=100))
        document.add_text(
            label=DocItemLabel.PARAGRAPH,
            text=f"Text from page {page_no}",
            prov=ProvenanceItem(
                page_no=page_no,
                bbox=BoundingBox(l=0, t=0, r=50, b=10),
                charspan=(0, len(f"Text from page {page_no}")),
            ),
        )
    return document


def test_parse_uses_recorded_hash_and_writes_one_page_anchored_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    incoming = tmp_path / "Quarterly notes.pptx"
    incoming.write_bytes(b"synthetic presentation")
    ingested = ingest_file(incoming, tmp_path)
    assert ingested.doc_hash is not None
    assert ingested.stored_path is not None
    incoming.unlink()
    converted: list[Path] = []

    def fake_convert(path: Path) -> DoclingDocument:
        converted.append(path)
        return _two_page_document()

    monkeypatch.setattr(parse, "_convert", fake_convert)
    note = parse.parse_document(ingested.doc_hash, tmp_path, "Quarterly notes.pptx")

    assert converted == [ingested.stored_path]
    assert note == tmp_path / "library" / f"Quarterly notes-{ingested.doc_hash[:12]}.md"
    assert note is not None
    content = note.read_text(encoding="utf-8")
    assert "# Quarterly notes\n\n## Slide 1\n\nText from page 1" in content
    assert "## Slide 2\n\nText from page 2" in content
    assert len(list((tmp_path / "library").glob("*.md"))) == 1
    frontmatter = validate_note(note, tmp_path)
    assert len(frontmatter.sources) == 1
    assert frontmatter.sources[0].doc_hash == ingested.doc_hash
    assert frontmatter.sources[0].page is None
    database = tmp_path / "index" / "metadata.sqlite3"
    with closing(sqlite3.connect(database)) as connection:
        rows = connection.execute(
            """SELECT document_hash, page_no, position, markdown FROM chunks
            ORDER BY page_no, position"""
        ).fetchall()
        assert rows == [
            (ingested.doc_hash, 1, 0, "Text from page 1"),
            (ingested.doc_hash, 2, 0, "Text from page 2"),
        ]
        foreign_key = connection.execute("PRAGMA foreign_key_list(chunks)").fetchone()
        assert foreign_key is not None
        assert foreign_key[2:5] == (
            "documents",
            "document_hash",
            "hash",
        )


def test_parse_chunks_follow_layout_order_and_replace_prior_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    incoming = tmp_path / "grouped.pdf"
    incoming.write_bytes(b"synthetic grouped document")
    ingested = ingest_file(incoming, tmp_path)
    assert ingested.doc_hash is not None
    document = _two_page_document()
    section = document.add_group(label=GroupLabel.SECTION)
    document.add_text(
        label=DocItemLabel.PARAGRAPH,
        text="Second block on page 2",
        prov=ProvenanceItem(
            page_no=2,
            bbox=BoundingBox(l=0, t=20, r=50, b=30),
            charspan=(0, 22),
        ),
        parent=section,
    )

    def convert_grouped(_path: Path) -> DoclingDocument:
        return document

    monkeypatch.setattr(parse, "_convert", convert_grouped)

    parse.parse_document(ingested.doc_hash, tmp_path, incoming.name)
    database = tmp_path / "index" / "metadata.sqlite3"
    with closing(sqlite3.connect(database)) as connection:
        rows = connection.execute(
            "SELECT page_no, position, markdown FROM chunks ORDER BY page_no, position"
        ).fetchall()
    assert rows == [
        (1, 0, "Text from page 1"),
        (2, 0, "Text from page 2"),
        (2, 1, "Second block on page 2"),
    ]

    def convert_ungrouped(_path: Path) -> DoclingDocument:
        return _two_page_document()

    monkeypatch.setattr(parse, "_convert", convert_ungrouped)
    parse.parse_document(ingested.doc_hash, tmp_path, incoming.name)
    with closing(sqlite3.connect(database)) as connection:
        rows = connection.execute(
            "SELECT page_no, position, markdown FROM chunks ORDER BY page_no, position"
        ).fetchall()
    assert rows == [(1, 0, "Text from page 1"), (2, 0, "Text from page 2")]
    assert len(list((tmp_path / "library").glob("*.md"))) == 1


def test_parse_skips_unsupported_stored_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    incoming = tmp_path / "plain.txt"
    incoming.write_text("synthetic text", encoding="utf-8")
    ingested = ingest_file(incoming, tmp_path)
    assert ingested.doc_hash is not None

    with caplog.at_level(logging.INFO, logger="errata.parse"):
        note = parse.parse_document(ingested.doc_hash, tmp_path, incoming.name)

    assert note is None
    assert "skipping unsupported document format" in caplog.text
    assert not (tmp_path / "library").exists()


def test_parse_keeps_unanchored_docx_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    incoming = tmp_path / "unanchored.docx"
    incoming.write_bytes(b"synthetic word document")
    ingested = ingest_file(incoming, tmp_path)
    assert ingested.doc_hash is not None
    document = DoclingDocument(name="synthetic")
    document.add_page(page_no=1, size=Size(width=100, height=100))
    document.add_text(label=DocItemLabel.PARAGRAPH, text="Unanchored text")

    def fake_convert(_path: Path) -> DoclingDocument:
        return document

    monkeypatch.setattr(parse, "_convert", fake_convert)
    note = parse.parse_document(ingested.doc_hash, tmp_path, incoming.name)

    assert note is not None
    assert "## Page 1\n\nUnanchored text" in note.read_text(encoding="utf-8")
    database = tmp_path / "index" / "metadata.sqlite3"
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute(
            "SELECT page_no, position, markdown FROM chunks"
        ).fetchall() == [(1, 0, "Unanchored text")]


def test_parse_requires_recorded_and_unchanged_original(tmp_path: Path) -> None:
    digest = hashlib.sha256(b"not stored").hexdigest()
    with pytest.raises(ValueError, match="not recorded"):
        parse.parse_document(digest, tmp_path, "missing.pdf")

    incoming = tmp_path / "changed.docx"
    incoming.write_bytes(b"first bytes")
    ingested = ingest_file(incoming, tmp_path)
    assert ingested.stored_path is not None
    assert ingested.doc_hash is not None
    ingested.stored_path.chmod(0o644)
    ingested.stored_path.write_bytes(b"changed bytes")
    with pytest.raises(ValueError, match="hash changed"):
        parse.parse_document(ingested.doc_hash, tmp_path, incoming.name)
