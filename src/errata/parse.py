"""Convert a stored document into one page-anchored library note."""

import logging
import os
import re
import tempfile
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import yaml
from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.document_converter import DocumentConverter
from docling_core.types.doc.document import DoclingDocument

from errata.ingest import hash_file
from errata.metadata import document_path

_LOG = logging.getLogger(__name__)
_FORMATS = {
    ".pdf": InputFormat.PDF,
    ".pptx": InputFormat.PPTX,
    ".docx": InputFormat.DOCX,
}


def _convert(path: Path) -> DoclingDocument:
    # Docling is called only here. Chunk indexing can use this module's output.
    converter = DocumentConverter(allowed_formats=list(_FORMATS.values()))
    result = converter.convert(path)
    if result.status not in (
        ConversionStatus.SUCCESS,
        ConversionStatus.PARTIAL_SUCCESS,
    ):
        raise ValueError(f"Docling conversion failed: {path}")
    return result.document


def _note_name(name: str, doc_hash: str) -> str:
    title = Path(name).stem
    safe = re.sub(r"[^\w .-]", "-", title, flags=re.UNICODE).strip(" .-")[:100]
    return f"{safe or 'document'}-{doc_hash[:12]}.md"


def _render_note(
    document: DoclingDocument, name: str, doc_hash: str, source: Path, root: Path
) -> str:
    title = Path(name).stem.strip() or "Document"
    reference = {
        "path": source.relative_to(root / "sources").as_posix(),
        "doc_hash": doc_hash,
        "page": None,
    }
    frontmatter = {
        "id": str(uuid5(NAMESPACE_URL, f"errata:document:{doc_hash}")),
        "vault": "library",
        "sensitivity": "library",
        "sources": [reference],
        "status": "established",
        "supersedes": [],
    }
    sections = [f"# {title}"]
    # Page-local export retains Docling's table and formula Markdown while
    # placing each page or slide under its own readable heading.
    page_numbers = sorted(document.pages) or [1]
    kind = "Slide" if source.suffix.lower() == ".pptx" else "Page"
    page_markdown = {
        page_no: document.export_to_markdown(page_no=page_no).strip()
        for page_no in page_numbers
    }
    if not any(page_markdown.values()):
        # DOCX items may have no page provenance even when the body has text.
        page_markdown[page_numbers[0]] = document.export_to_markdown().strip()
    for page_no in page_numbers:
        sections.append(f"## {kind} {page_no}")
        if page_markdown[page_no]:
            sections.append(page_markdown[page_no])
    return f"---\n{yaml.safe_dump(frontmatter, sort_keys=False)}---\n\n" + (
        "\n\n".join(sections) + "\n"
    )


def parse_document(doc_hash: str, root: Path, original_name: str) -> Path | None:
    """Parse the original recorded by hash and write its single library note.

    The hash is the document identity because an incoming file can be moved or
    renamed after ingestion. The name is only a label for the generated note.
    """
    root = root.resolve()
    source = document_path(root, doc_hash)
    if source is None:
        raise ValueError(f"document hash is not recorded: {doc_hash}")
    if source.suffix.lower() not in _FORMATS:
        _LOG.info("skipping unsupported document format: %s", source)
        return None
    source_root = (root / "sources").resolve()
    source = source.resolve()
    if not source.is_relative_to(source_root) or not source.is_file():
        raise FileNotFoundError(f"recorded original is missing: {source}")
    if hash_file(source) != doc_hash:
        raise ValueError(f"recorded original hash changed: {source}")

    document = _convert(source)
    note = root / "library" / _note_name(original_name, doc_hash)
    content = _render_note(document, original_name, doc_hash, source, root)
    note.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=note.parent, prefix=".parse-", delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(content)
        os.replace(temporary, note)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return note
