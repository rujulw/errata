"""Tests for document conversion into the library vault."""

import hashlib
from pathlib import Path

import pytest
from docx import Document

from errata.cli import main
from errata.note_schema import validate_note


def test_add_converts_docx_to_valid_library_markdown(tmp_path: Path) -> None:
    source = tmp_path / "sample.docx"
    document = Document()
    document.add_heading("Synthetic heading", level=1)
    document.add_paragraph("A known phrase for conversion.")
    document.save(str(source))

    main(["add", str(source), str(tmp_path)])

    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    note = tmp_path / "library" / f"{digest}.docx.md"
    content = note.read_text(encoding="utf-8")
    assert "# Synthetic heading" in content
    assert "A known phrase for conversion." in content
    frontmatter = validate_note(note, tmp_path)
    assert frontmatter.sources[0].doc_hash == digest
    assert frontmatter.sources[0].page is None


def test_add_logs_and_skips_unsupported_conversion(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = tmp_path / "sample.xyz"
    source.write_text("Synthetic source", encoding="utf-8")

    main(["add", str(source), str(tmp_path)])

    assert "Unsupported document format, skipping" in caplog.text
    assert not (tmp_path / "library").exists()
    assert list((tmp_path / "sources").rglob("*.xyz"))
