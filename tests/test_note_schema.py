"""Smoke test for the note frontmatter validator."""

import hashlib
from pathlib import Path

from errata.note_schema import validate_note


def test_valid_note_resolves_its_original(tmp_path: Path) -> None:
    source_dir = tmp_path / "sources"
    source_dir.mkdir()
    original = source_dir / "sample.txt"
    original.write_bytes(b"Synthetic source text.\n")
    digest = hashlib.sha256(original.read_bytes()).hexdigest()

    vault_dir = tmp_path / "library"
    vault_dir.mkdir()
    note = vault_dir / "claim.md"
    note.write_text(
        "---\n"
        "id: 68f4dd84-6721-4f65-a886-cdd480f70d25\n"
        "vault: library\n"
        "sensitivity: library\n"
        "sources:\n"
        "  - path: sample.txt\n"
        f"    doc_hash: {digest}\n"
        "    page: null\n"
        "status: established\n"
        "supersedes: []\n"
        "---\n"
        "# Synthetic claim\n",
        encoding="utf-8",
    )

    frontmatter = validate_note(note, tmp_path)
    assert frontmatter.sources[0].doc_hash == digest
