"""Convert stored PDF and Office originals to library Markdown."""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
import uuid
from pathlib import Path

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

_SUPPORTED_SUFFIXES = frozenset({".pdf", ".pptx", ".docx"})
_LOG = logging.getLogger(__name__)


def convert_document(source: Path) -> str | None:
    """Convert one supported local original; log and skip unsupported input."""
    if source.suffix.lower() not in _SUPPORTED_SUFFIXES:
        _LOG.warning("Unsupported document format, skipping: %s", source)
        return None

    try:
        converter = DocumentConverter(
            allowed_formats=[InputFormat.PDF, InputFormat.PPTX, InputFormat.DOCX],
            format_options={
                InputFormat.PDF: PdfFormatOption(
                    pipeline_options=PdfPipelineOptions(do_formula_enrichment=True)
                )
            },
        )
        result = converter.convert(source)
        if result.status not in (
            ConversionStatus.SUCCESS,
            ConversionStatus.PARTIAL_SUCCESS,
        ):
            _LOG.warning("Document conversion failed for %s: %s", source, result.status)
            return None
        markdown = result.document.export_to_markdown()
    except Exception:
        _LOG.exception("Document conversion failed for %s", source)
        return None

    if not markdown.strip():
        _LOG.warning("Document conversion produced no text: %s", source)
        return None
    return markdown


def write_library_markdown(source: Path, root: Path) -> Path | None:
    """Write a stored original's Markdown to the library vault."""
    relative_source = source.resolve().relative_to((root / "sources").resolve())
    destination = root / "library" / f"{source.name}.md"
    if destination.exists():
        return destination

    markdown = convert_document(source)
    if markdown is None:
        return None

    with source.open("rb") as original:
        digest = hashlib.file_digest(original, "sha256").hexdigest()
    note_id = uuid.uuid5(
        uuid.NAMESPACE_URL, f"errata:source:{relative_source.as_posix()}"
    )
    frontmatter = (
        "---\n"
        f"id: {note_id}\n"
        "vault: library\n"
        "sensitivity: library\n"
        "sources:\n"
        f"  - path: {relative_source.as_posix()}\n"
        f"    doc_hash: {digest}\n"
        "    page: null\n"
        "status: capture\n"
        "supersedes: []\n"
        "---\n\n"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix=".parse-",
            dir=destination.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(frontmatter + markdown.rstrip() + "\n")
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return destination
