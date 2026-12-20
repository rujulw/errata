"""Hash incoming files and skip originals already stored by content."""

import hashlib
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from errata.metadata import document_path, record_document
from errata.sources import store_original


@dataclass(frozen=True)
class IngestResult:
    """The result of checking and storing one candidate file."""

    status: Literal["stored", "duplicate", "template"]
    doc_hash: str | None
    stored_path: Path | None


def hash_file(path: Path) -> str:
    """Return the SHA-256 digest of a file without loading it all into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_vault_template(path: Path, root: Path) -> bool:
    candidate = Path(os.path.abspath(path))
    resolved = path.resolve()
    for vault in ("library", "private"):
        templates = root / vault / "templates"
        if candidate.is_relative_to(
            Path(os.path.abspath(templates))
        ) or resolved.is_relative_to(templates.resolve()):
            return True
    return False


def _stored_by_hash(sources: Path, doc_hash: str) -> Path | None:
    bucket = sources / doc_hash[:2]
    if not bucket.is_dir():
        return None
    for candidate in sorted(bucket.iterdir()):
        if candidate.name != doc_hash and not candidate.name.startswith(f"{doc_hash}."):
            continue
        mode = candidate.lstat().st_mode
        if not stat.S_ISREG(mode) or hash_file(candidate) != doc_hash:
            raise FileExistsError(f"stored original differs: {candidate}")
        return candidate
    return None


def ingest_file(path: Path, root: Path) -> IngestResult:
    """Store a new original, or return its existing content-addressed path."""
    root = root.resolve()
    if _is_vault_template(path, root):
        return IngestResult("template", None, None)

    doc_hash = hash_file(path)
    sources = root / "sources"
    recorded = document_path(root, doc_hash)
    if recorded is not None:
        if not recorded.is_file() or hash_file(recorded) != doc_hash:
            raise FileNotFoundError(
                f"recorded original is missing or changed: {recorded}"
            )
        return IngestResult("duplicate", doc_hash, recorded)

    existing = _stored_by_hash(sources, doc_hash)
    if existing is not None:
        record_document(root, doc_hash, existing)
        return IngestResult("duplicate", doc_hash, existing)

    stored = store_original(path, sources)
    if stored.name[:64] != doc_hash:
        raise OSError(f"source changed during ingestion: {path}")
    record_document(root, doc_hash, stored)
    return IngestResult("stored", doc_hash, stored)
