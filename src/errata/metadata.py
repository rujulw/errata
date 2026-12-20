"""SQLite records for stored document originals."""

import mimetypes
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path


def document_path(root: Path, doc_hash: str) -> Path | None:
    """Return the recorded original path for a hash, if the index exists."""
    database = root / "index" / "metadata.sqlite3"
    if not database.is_file():
        return None
    with closing(sqlite3.connect(database)) as connection:
        row = connection.execute(
            "SELECT path FROM documents WHERE hash = ?", (doc_hash,)
        ).fetchone()
    if row is None:
        return None
    return root / str(row[0])


def record_document(root: Path, doc_hash: str, stored: Path) -> None:
    """Record a stored original once, using its content hash as identity."""
    index = root / "index"
    index.mkdir(parents=True, exist_ok=True)
    file_type = mimetypes.guess_type(stored.name)[0] or "application/octet-stream"
    with closing(sqlite3.connect(index / "metadata.sqlite3")) as connection:
        with connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS documents (
                    hash TEXT PRIMARY KEY,
                    path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    ingested_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """INSERT OR IGNORE INTO documents
                    (hash, path, file_type, size_bytes, ingested_at)
                    VALUES (?, ?, ?, ?, ?)""",
                (
                    doc_hash,
                    stored.relative_to(root).as_posix(),
                    file_type,
                    stored.stat().st_size,
                    datetime.now(UTC).isoformat(),
                ),
            )


def replace_document_chunks(
    root: Path, doc_hash: str, chunks: Sequence[tuple[int, int, str]]
) -> None:
    """Replace a document's layout chunks in one transaction."""
    database = root / "index" / "metadata.sqlite3"
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS chunks (
                    document_hash TEXT NOT NULL
                        REFERENCES documents(hash) ON DELETE CASCADE,
                    page_no INTEGER NOT NULL CHECK (page_no > 0),
                    position INTEGER NOT NULL CHECK (position >= 0),
                    markdown TEXT NOT NULL CHECK (length(markdown) > 0),
                    PRIMARY KEY (document_hash, page_no, position)
                )"""
            )
            # Paths can change after ingestion. The immutable document hash keeps
            # every chunk tied to the original recorded in documents.
            connection.execute(
                "DELETE FROM chunks WHERE document_hash = ?", (doc_hash,)
            )
            connection.executemany(
                """INSERT INTO chunks (document_hash, page_no, position, markdown)
                VALUES (?, ?, ?, ?)""",
                (
                    (doc_hash, page_no, position, markdown)
                    for page_no, position, markdown in chunks
                ),
            )
