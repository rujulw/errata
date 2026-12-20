"""Tests for converting stored originals into library notes."""

import hashlib
import logging
import re
import sqlite3
from contextlib import closing
from functools import partial
from pathlib import Path

import pytest
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import NativePdfPipelineOptions
from docling.document_converter import DocumentConverter, NativePdfFormatOption
from docling_core.types.doc.base import BoundingBox, Size
from docling_core.types.doc.common.reference import ProvenanceItem
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.labels import DocItemLabel, GroupLabel

from errata import parse
from errata.ingest import ingest_file
from errata.note_schema import validate_note

_FIXTURES = Path(__file__).parent / "fixtures" / "parse"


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


@pytest.mark.parametrize(
    ("filename", "page_numbers", "heading"),
    [
        ("sample-pages.pdf", [1, 2], "Page"),
        ("sample-results.pptx", [1, 2], "Slide"),
        ("field-summary.docx", [1], "Page"),
    ],
)
def test_parse_real_documents_keep_page_anchors_and_content(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    page_numbers: list[int],
    heading: str,
) -> None:
    fixture = _FIXTURES / filename
    ingested = ingest_file(fixture, tmp_path)
    assert ingested.doc_hash is not None

    if fixture.suffix == ".pdf":
        # The native PDF pipeline reads embedded text without downloading layout
        # weights. This fixture tests page provenance in an offline test run.
        monkeypatch.setattr(
            parse,
            "DocumentConverter",
            partial(
                DocumentConverter,
                format_options={
                    InputFormat.PDF: NativePdfFormatOption(
                        pipeline_options=NativePdfPipelineOptions()
                    )
                },
            ),
        )

    note = parse.parse_document(ingested.doc_hash, tmp_path, filename)
    assert note is not None
    markdown = note.read_text(encoding="utf-8")
    for page_no in page_numbers:
        assert f"## {heading} {page_no}\n" in markdown
    assert len(list((tmp_path / "library").glob("*.md"))) == 1

    with closing(sqlite3.connect(tmp_path / "index" / "metadata.sqlite3")) as db:
        rows = db.execute(
            """SELECT document_hash, page_no, position, markdown FROM chunks
            ORDER BY page_no, position"""
        ).fetchall()
        assert db.execute("SELECT hash FROM documents").fetchall() == [
            (ingested.doc_hash,)
        ]

    assert rows
    assert all(row[0] == ingested.doc_hash for row in rows)
    assert sorted({row[1] for row in rows}) == page_numbers
    for page_no in page_numbers:
        assert [row[2] for row in rows if row[1] == page_no] == list(
            range(sum(row[1] == page_no for row in rows))
        )

    if fixture.suffix == ".pdf":
        assert "Synthetic page one" in markdown.split("## Page 2")[0]
        second_page = markdown.split("## Page 2")[1]
        assert "Synthetic page two" in second_page
        assert "Sample Count\n\nAlpha 12\n\nBeta 7" in second_page
    elif fixture.suffix == ".pptx":
        assert "Sample overview" in markdown.split("## Slide 2")[0]
        assert "Sample results" in markdown.split("## Slide 2")[1]

    if fixture.suffix != ".pdf":
        table_chunks = [row[3] for row in rows if "| Sample" in row[3]]
        assert len(table_chunks) == 1
        assert re.search(r"\| Alpha\s+\|\s+12 \|", table_chunks[0])
        assert re.search(r"\| Beta\s+\|\s+7 \|", table_chunks[0])
        assert table_chunks[0] in markdown
    assert any("total = alpha + beta = 19" in row[3] for row in rows)
    assert "total = alpha + beta = 19" in markdown
