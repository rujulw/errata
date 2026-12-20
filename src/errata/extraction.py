"""Extract page-aware blocks from watched source files."""

import re
from pathlib import Path

from errata.incremental import Chunk


def extract_chunks(source: Path) -> list[Chunk]:
    """Read text files directly and use Docling for PDF and Office files."""
    suffix = source.suffix.lower()
    if suffix in {".md", ".txt"}:
        text = source.read_text(encoding="utf-8")
        chunks: list[Chunk] = []
        for page_number, page_text in enumerate(text.split("\f"), start=1):
            for block in re.split(r"\n\s*\n", page_text):
                if block.strip():
                    chunks.append(
                        Chunk(
                            text=block.strip(),
                            page=page_number if "\f" in text else None,
                        )
                    )
        return chunks
    if suffix not in {".pdf", ".docx", ".pptx"}:
        raise ValueError(f"unsupported source format: {source}")

    from docling.datamodel.base_models import ConversionStatus, InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.types.doc.items.node import DocItem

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
        raise ValueError(f"document conversion failed: {source}: {result.status}")
    chunks = []
    for index, (item, _) in enumerate(result.document.iterate_items(with_groups=True)):
        if not isinstance(item, DocItem):
            continue
        markdown = result.document.export_to_markdown(
            from_element=index, to_element=index + 1
        ).strip()
        if markdown:
            page = item.prov[0].page_no if item.prov else None
            chunks.append(Chunk(text=markdown, page=page))
    if not chunks:
        raise ValueError(f"document conversion produced no text: {source}")
    return chunks
