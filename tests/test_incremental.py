"""Basic checks for the persistent chunk delta."""

import sqlite3
from pathlib import Path

from errata.extraction import extract_chunks
from errata.incremental import Chunk, ChunkIndex
from errata.watcher import FileChange


def test_unchanged_chunks_are_not_reindexed_and_deletion_retires_them(
    tmp_path: Path,
) -> None:
    database = tmp_path / "index" / "metadata.sqlite3"
    source = tmp_path / "sources" / "note.md"
    index = ChunkIndex(database)
    try:
        first = index.apply_change(
            FileChange(source, "created"), [Chunk("sample text")]
        )
        assert len(first.changed) == 1
        assert first.retired == ()
    finally:
        index.close()

    index = ChunkIndex(database)
    try:
        assert (
            index.apply_change(
                FileChange(source, "modified"), [Chunk("sample text")]
            ).changed
            == ()
        )
        deleted = index.apply_change(FileChange(source, "deleted"), None)
        assert deleted.retired == (first.changed[0].id,)
    finally:
        index.close()

    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT retired FROM chunks").fetchone() == (1,)
        assert connection.execute("SELECT count(*) FROM chunk_fts").fetchone() == (0,)


def test_text_extraction_keeps_explicit_page_boundaries(tmp_path: Path) -> None:
    source = tmp_path / "source.txt"
    source.write_text("first block\n\nsecond block\fnext page", encoding="utf-8")
    assert extract_chunks(source) == [
        Chunk("first block", 1),
        Chunk("second block", 1),
        Chunk("next page", 2),
    ]
