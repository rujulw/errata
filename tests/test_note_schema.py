"""Boundary tests for the note frontmatter contract."""

import hashlib
from pathlib import Path

import pytest

from errata.note_schema import validate_note


@pytest.fixture
def note_workspace(tmp_path: Path) -> tuple[Path, Path, str]:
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
    return note, tmp_path, digest


def _replace(note: Path, old: str, new: str) -> None:
    content = note.read_text(encoding="utf-8")
    assert old in content
    note.write_text(content.replace(old, new, 1), encoding="utf-8")


def test_valid_note_resolves_its_original(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, digest = note_workspace
    frontmatter = validate_note(note, root)
    assert frontmatter.sources[0].doc_hash == digest
    assert frontmatter.sources[0].page is None


@pytest.mark.parametrize("status", ["capture", "established", "corrected", "retired"])
def test_all_lifecycle_statuses_are_valid(
    note_workspace: tuple[Path, Path, str], status: str
) -> None:
    note, root, _ = note_workspace
    _replace(note, "status: established", f"status: {status}")
    assert validate_note(note, root).status == status


def test_private_note_without_source_is_valid(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, digest = note_workspace
    private_dir = root / "private"
    private_dir.mkdir()
    private_note = note.rename(private_dir / note.name)
    _replace(private_note, "vault: library", "vault: private")
    _replace(private_note, "sensitivity: library", "sensitivity: private")
    _replace(
        private_note,
        f"sources:\n  - path: sample.txt\n    doc_hash: {digest}\n    page: null",
        "sources: []",
    )
    assert validate_note(private_note, root).sources == []


def test_public_library_note_with_numbered_source_is_valid(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, _ = note_workspace
    _replace(note, "sensitivity: library", "sensitivity: public")
    _replace(note, "page: null", "page: 1")
    frontmatter = validate_note(note, root)
    assert frontmatter.sensitivity == "public"
    assert frontmatter.sources[0].page == 1


def test_corrected_note_retains_its_superseded_claim(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, _ = note_workspace
    _replace(note, "status: established", "status: corrected")
    original_text = note.read_text(encoding="utf-8")
    assert validate_note(note, root).status == "corrected"
    assert note.read_text(encoding="utf-8") == original_text
    assert "# Synthetic claim" in original_text


def test_missing_sensitivity_is_rejected(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, _ = note_workspace
    _replace(note, "sensitivity: library\n", "")
    with pytest.raises(ValueError, match="sensitivity"):
        validate_note(note, root)


def test_unknown_status_is_rejected(note_workspace: tuple[Path, Path, str]) -> None:
    note, root, _ = note_workspace
    _replace(note, "status: established", "status: pending")
    with pytest.raises(ValueError, match="status"):
        validate_note(note, root)


def test_unknown_tier_is_rejected(note_workspace: tuple[Path, Path, str]) -> None:
    note, root, _ = note_workspace
    _replace(note, "sensitivity: library", "sensitivity: confidential")
    with pytest.raises(ValueError, match="sensitivity"):
        validate_note(note, root)


@pytest.mark.parametrize(
    ("vault", "sensitivity"),
    [("library", "private"), ("private", "public"), ("private", "library")],
)
def test_sensitivity_must_fit_vault(
    note_workspace: tuple[Path, Path, str], vault: str, sensitivity: str
) -> None:
    note, root, _ = note_workspace
    if vault == "private":
        private_dir = root / "private"
        private_dir.mkdir()
        note = note.rename(private_dir / note.name)
        _replace(note, "vault: library", "vault: private")
    _replace(note, "sensitivity: library", f"sensitivity: {sensitivity}")
    with pytest.raises(ValueError, match="sensitivity"):
        validate_note(note, root)


def test_frontmatter_vault_must_match_note_path(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, _ = note_workspace
    _replace(note, "vault: library", "vault: private")
    _replace(note, "sensitivity: library", "sensitivity: private")
    with pytest.raises(ValueError, match="vault does not match note location"):
        validate_note(note, root)


@pytest.mark.parametrize(
    "bad_path",
    ["missing.txt", "../sample.txt", "/tmp/sample.txt", "sub/../../sample.txt"],
)
def test_missing_or_escaping_source_is_rejected(
    note_workspace: tuple[Path, Path, str], bad_path: str
) -> None:
    note, root, _ = note_workspace
    _replace(note, "path: sample.txt", f"path: {bad_path}")
    with pytest.raises(ValueError, match="source path|source does not resolve"):
        validate_note(note, root)


def test_source_symlink_cannot_escape_sources(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, _ = note_workspace
    (root / "outside.txt").write_bytes(b"Synthetic source text.\n")
    (root / "sources" / "outside.txt").symlink_to(root / "outside.txt")
    _replace(note, "path: sample.txt", "path: outside.txt")
    with pytest.raises(ValueError, match="source does not resolve"):
        validate_note(note, root)


def test_source_hash_must_match_file_bytes(
    note_workspace: tuple[Path, Path, str],
) -> None:
    note, root, _ = note_workspace
    (root / "sources" / "sample.txt").write_bytes(b"Changed source text.\n")
    with pytest.raises(ValueError, match="source hash does not match"):
        validate_note(note, root)


@pytest.mark.parametrize("field", ["doc_hash", "page"])
def test_source_reference_requires_hash_and_page(
    note_workspace: tuple[Path, Path, str], field: str
) -> None:
    note, root, digest = note_workspace
    line = f"    {field}: {digest if field == 'doc_hash' else 'null'}\n"
    _replace(note, line, "")
    with pytest.raises(ValueError, match=field):
        validate_note(note, root)


@pytest.mark.parametrize("page", ["0", "-1", '"1"'])
def test_page_must_be_positive_integer_or_null(
    note_workspace: tuple[Path, Path, str], page: str
) -> None:
    note, root, _ = note_workspace
    _replace(note, "page: null", f"page: {page}")
    with pytest.raises(ValueError, match="page"):
        validate_note(note, root)


def test_duplicate_tier_is_rejected(note_workspace: tuple[Path, Path, str]) -> None:
    note, root, _ = note_workspace
    _replace(note, "sensitivity: library", "sensitivity: library\nsensitivity: public")
    with pytest.raises(ValueError, match="duplicate frontmatter key: sensitivity"):
        validate_note(note, root)


def test_yaml_alias_is_rejected(note_workspace: tuple[Path, Path, str]) -> None:
    note, root, _ = note_workspace
    _replace(note, "vault: library", "vault: &tier library")
    _replace(note, "sensitivity: library", "sensitivity: *tier")
    with pytest.raises(ValueError, match="YAML aliases are not allowed"):
        validate_note(note, root)
