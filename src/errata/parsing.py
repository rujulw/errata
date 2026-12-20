"""Convert stored PDF and Office originals to library Markdown."""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc.items.node import DocItem

_SUPPORTED_SUFFIXES = frozenset({".pdf", ".pptx", ".docx"})
_LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class MarkdownChunk:
    """Markdown for one Docling layout block and its source page or slide."""

    markdown: str
    page: int | None


def convert_document(source: Path) -> list[MarkdownChunk] | None:
    """Convert a local original into layout blocks with page provenance."""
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
        chunks: list[MarkdownChunk] = []
        # Docling's exporter counts groups in from_element/to_element. Iterate
        # with groups to use the same positions while emitting only content items.
        for index, (item, _) in enumerate(
            result.document.iterate_items(with_groups=True)
        ):
            if not isinstance(item, DocItem):
                continue
            markdown = result.document.export_to_markdown(
                from_element=index, to_element=index + 1
            ).strip()
            if markdown:
                page = item.prov[0].page_no if item.prov else None
                chunks.append(MarkdownChunk(markdown=markdown, page=page))
    except Exception:
        _LOG.exception("Document conversion failed for %s", source)
        return None

    if not chunks:
        _LOG.warning("Document conversion produced no text: %s", source)
        return None
    return chunks


def write_library_markdown(source: Path, root: Path) -> list[Path]:
    """Write one source-backed library note per Docling layout block."""
    relative_source = source.resolve().relative_to((root / "sources").resolve())
    chunks = convert_document(source)
    if chunks is None:
        return []

    with source.open("rb") as original:
        digest = hashlib.file_digest(original, "sha256").hexdigest()
    destinations: list[Path] = []
    for index, chunk in enumerate(chunks, start=1):
        destination = root / "library" / f"{source.name}.block-{index:04d}.md"
        destinations.append(destination)
        if destination.exists():
            continue
        note_id = uuid.uuid5(
            uuid.NAMESPACE_URL,
            f"errata:source:{relative_source.as_posix()}:block:{index}",
        )
        page = str(chunk.page) if chunk.page is not None else "null"
        frontmatter = (
            "---\n"
            f"id: {note_id}\n"
            "vault: library\n"
            "sensitivity: library\n"
            "sources:\n"
            f"  - path: {relative_source.as_posix()}\n"
            f"    doc_hash: {digest}\n"
            f"    page: {page}\n"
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
                temporary.write(frontmatter + chunk.markdown + "\n")
            os.replace(temporary_path, destination)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
    return destinations
