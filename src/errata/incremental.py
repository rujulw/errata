"""Apply source changes to the searchable chunk index."""

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from errata.watcher import FileChange


@dataclass(frozen=True)
class Chunk:
    """One extracted layout block and its optional page or slide number."""

    text: str
    page: int | None = None


@dataclass(frozen=True)
class IndexedChunk:
    """A chunk added to the searchable index."""

    id: str
    text: str
    page: int | None
    position: int


@dataclass(frozen=True)
class ReingestResult:
    """The changed and retired chunk IDs from an index update."""

    changed: tuple[IndexedChunk, ...]
    retired: tuple[str, ...]


class ChunkIndex:
    """Keep active chunks in SQLite and report changed chunks."""

    def __init__(self, database: Path) -> None:
        database.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(database)
        with self._connection:
            self._connection.execute(
                """CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    source_path TEXT NOT NULL,
                    page INTEGER,
                    position INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    text TEXT NOT NULL,
                    retired INTEGER NOT NULL DEFAULT 0
                )"""
            )
            self._connection.execute(
                "CREATE INDEX IF NOT EXISTS chunks_by_source "
                "ON chunks(source_path, retired)"
            )
            self._connection.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS chunk_fts "
                "USING fts5(id UNINDEXED, text)"
            )

    def close(self) -> None:
        """Close the SQLite connection."""
        self._connection.close()

    def reingest(self, source: Path, chunks: list[Chunk]) -> ReingestResult:
        """Replace only changed blocks and retire blocks missing from the source."""
        source_path = str(source.resolve())
        positions: dict[int | None, int] = {}
        incoming: dict[str, IndexedChunk] = {}
        for chunk in chunks:
            position = positions.get(chunk.page, 0)
            positions[chunk.page] = position + 1
            content_hash = hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
            identity = json.dumps(
                [source_path, chunk.page, position, content_hash],
                separators=(",", ":"),
            )
            chunk_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
            incoming[chunk_id] = IndexedChunk(
                id=chunk_id,
                text=chunk.text,
                page=chunk.page,
                position=position,
            )

        active = {
            row[0]
            for row in self._connection.execute(
                "SELECT id FROM chunks WHERE source_path = ? AND retired = 0",
                (source_path,),
            )
        }
        retired = tuple(sorted(active - incoming.keys()))
        changed: list[IndexedChunk] = []
        with self._connection:
            for chunk_id in retired:
                self._connection.execute(
                    "UPDATE chunks SET retired = 1 WHERE id = ?", (chunk_id,)
                )
                self._connection.execute(
                    "DELETE FROM chunk_fts WHERE id = ?", (chunk_id,)
                )
            for chunk_id, chunk in incoming.items():
                if chunk_id in active:
                    continue
                content_hash = hashlib.sha256(chunk.text.encode("utf-8")).hexdigest()
                self._connection.execute(
                    """INSERT INTO chunks
                    (id, source_path, page, position, content_hash, text, retired)
                    VALUES (?, ?, ?, ?, ?, ?, 0)
                    ON CONFLICT(id) DO UPDATE SET retired = 0""",
                    (
                        chunk_id,
                        source_path,
                        chunk.page,
                        chunk.position,
                        content_hash,
                        chunk.text,
                    ),
                )
                self._connection.execute(
                    "INSERT INTO chunk_fts(id, text) VALUES (?, ?)",
                    (chunk_id, chunk.text),
                )
                changed.append(chunk)
        return ReingestResult(tuple(changed), retired)

    def apply_change(
        self, change: FileChange, chunks: list[Chunk] | None
    ) -> ReingestResult:
        """Retire a deletion or index successfully extracted source chunks."""
        if change.kind == "deleted":
            return self.reingest(change.path, [])
        if chunks is None:
            raise ValueError("created and modified files require extracted chunks")
        return self.reingest(change.path, chunks)
