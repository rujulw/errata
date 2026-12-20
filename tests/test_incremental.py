"""Basic checks for the persistent chunk delta."""

import sqlite3
from pathlib import Path

from errata.extraction import extract_chunks
from errata.incremental import Chunk, ChunkIndex
from errata.watcher import FileChange, FolderWatcher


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


def test_edit_reindexes_only_the_changed_page_chunk(tmp_path: Path) -> None:
    sources = tmp_path / "sources"
    sources.mkdir()
    source = sources / "report.txt"
    source.write_text(
        "opening page\foriginal paragraph\n\nsteady paragraph\fclosing page",
        encoding="utf-8",
    )
    watcher = FolderWatcher([sources])
    index = ChunkIndex(tmp_path / "index" / "metadata.sqlite3")
    try:
        watcher.scan()
        created = watcher.changes.get_nowait()
        assert created == FileChange(source, "created")
        first = index.apply_change(created, extract_chunks(source))
        original_ids = {(chunk.page, chunk.text): chunk.id for chunk in first.changed}
        assert len(original_ids) == 4

        source.write_text(
            "opening page\frevised paragraph with more text\n\n"
            "steady paragraph\fclosing page",
            encoding="utf-8",
        )
        watcher.scan()
        modified = watcher.changes.get_nowait()
        assert modified == FileChange(source, "modified")
        assert watcher.changes.empty()
        second = index.apply_change(modified, extract_chunks(source))

        assert [
            (chunk.page, chunk.position, chunk.text) for chunk in second.changed
        ] == [(2, 0, "revised paragraph with more text")]
        assert second.retired == (original_ids[(2, "original paragraph")],)
        unchanged_ids = {
            original_ids[(1, "opening page")],
            original_ids[(2, "steady paragraph")],
            original_ids[(3, "closing page")],
        }
        with sqlite3.connect(tmp_path / "index" / "metadata.sqlite3") as connection:
            active_ids = {
                row[0]
                for row in connection.execute("SELECT id FROM chunks WHERE retired = 0")
            }
            fts_ids = {row[0] for row in connection.execute("SELECT id FROM chunk_fts")}
            assert connection.execute(
                "SELECT retired FROM chunks WHERE id = ?", second.retired
            ).fetchone() == (1,)
        assert active_ids == unchanged_ids | {second.changed[0].id}
        assert fts_ids == active_ids
    finally:
        index.close()
