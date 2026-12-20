"""SQLite records for stored document originals."""

import mimetypes
import sqlite3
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
