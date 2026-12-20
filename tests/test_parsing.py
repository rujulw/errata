"""Tests for document conversion into the library vault."""

import hashlib
from pathlib import Path

import pytest
from docling.datamodel.pipeline_options import (
    NativePdfPipelineOptions,
    PdfPipelineOptions,
)
from docling.document_converter import PdfFormatOption
from docling.pipeline.native_pdf_pipeline import NativePdfPipeline
from docx import Document

import errata.parsing as parsing
from errata.cli import main
from errata.note_schema import validate_note

_FIXTURES = Path(__file__).parent / "fixtures" / "parse"


def _add_fixture(name: str, root: Path) -> list[Path]:
    source = _FIXTURES / name
    main(["add", str(source), str(root)])
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    notes = sorted((root / "library").glob("*.md"))
    assert notes
    for note in notes:
        frontmatter = validate_note(note, root)
        assert frontmatter.sources[0].doc_hash == digest
    return notes


def test_docx_fixture_keeps_table_and_formula_in_separate_blocks(
    tmp_path: Path,
) -> None:
    notes = _add_fixture("table-formula.docx", tmp_path)

    contents = [note.read_text(encoding="utf-8") for note in notes]
    table_notes = [content for content in contents if "| Quantity" in content]
    formula_notes = [content for content in contents if "Formula: E = mc²" in content]
    assert len(table_notes) == 1
    assert "| Distance" in table_notes[0]
    assert "| 12 km" in table_notes[0]
    assert len(formula_notes) == 1
    assert "| Quantity" not in formula_notes[0]
    assert all(validate_note(note, tmp_path).sources[0].page is None for note in notes)


def test_pptx_fixture_keeps_each_slide_anchor(tmp_path: Path) -> None:
    notes = _add_fixture("two-slides.pptx", tmp_path)

    assert len(notes) == 4
    expected = {
        "First slide": 1,
        "Copper sample": 1,
        "Second slide": 2,
        "Silver sample": 2,
    }
    for note in notes:
        body = note.read_text(encoding="utf-8").split("---\n", 2)[2]
        assert body.strip() in expected
        assert validate_note(note, tmp_path).sources[0].page == expected[body.strip()]


def test_pdf_fixture_keeps_each_page_anchor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The native Docling PDF pipeline checks text provenance without downloading
    # layout model weights. The production pipeline keeps its layout settings.
    def model_free_pdf_option(
        *, pipeline_options: PdfPipelineOptions
    ) -> PdfFormatOption:
        assert pipeline_options.do_formula_enrichment
        return PdfFormatOption(
            pipeline_cls=NativePdfPipeline,
            pipeline_options=NativePdfPipelineOptions(),
        )

    monkeypatch.setattr(parsing, "PdfFormatOption", model_free_pdf_option)
    notes = _add_fixture("two-pages.pdf", tmp_path)

    assert len(notes) == 2
    expected = {"PDF first page marker": 1, "PDF second page marker": 2}
    for note in notes:
        body = note.read_text(encoding="utf-8").split("---\n", 2)[2]
        assert body.strip() in expected
        assert validate_note(note, tmp_path).sources[0].page == expected[body.strip()]


def test_add_converts_docx_to_valid_library_markdown(tmp_path: Path) -> None:
    source = tmp_path / "sample.docx"
    document = Document()
    document.add_heading("Synthetic heading", level=1)
    document.add_paragraph("A known phrase for conversion.")
    document.save(str(source))

    main(["add", str(source), str(tmp_path)])

    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    notes = sorted((tmp_path / "library").glob("*.md"))
    assert len(notes) == 2
    contents = [note.read_text(encoding="utf-8") for note in notes]
    assert "# Synthetic heading" in contents[0]
    assert "A known phrase for conversion." in contents[1]
    for note in notes:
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
