"""Tests for vault initialization."""

import stat
from pathlib import Path

from errata.cli import main
from errata.note_schema import validate_note


def test_init_creates_vaults_sources_and_templates(tmp_path: Path) -> None:
    main(["--home", str(tmp_path), "init"])

    assert (tmp_path / "library").is_dir()
    assert (tmp_path / "private").is_dir()
    assert (tmp_path / "sources").is_dir()
    assert (tmp_path / "library/templates/document.md").read_text().startswith("---\n")
    assert (tmp_path / "private/templates/note.md").read_text().startswith("---\n")


def test_init_preserves_existing_vault_contents_on_rerun(tmp_path: Path) -> None:
    main(["--home", str(tmp_path), "init"])
    library_template = tmp_path / "library/templates/document.md"
    private_template = tmp_path / "private/templates/note.md"
    library_template.write_text("# Custom document\n", encoding="utf-8")
    private_template.write_text("# Custom note\n", encoding="utf-8")
    note = tmp_path / "private/entry.md"
    note.write_text("# Existing entry\n", encoding="utf-8")

    main(["--home", str(tmp_path), "init"])

    assert library_template.read_text(encoding="utf-8") == "# Custom document\n"
    assert private_template.read_text(encoding="utf-8") == "# Custom note\n"
    assert note.read_text(encoding="utf-8") == "# Existing entry\n"
    assert (tmp_path / "sources").is_dir()


def test_templates_pass_note_validation(tmp_path: Path) -> None:
    main(["--home", str(tmp_path), "init"])

    library = validate_note(tmp_path / "library/templates/document.md", tmp_path)
    private = validate_note(tmp_path / "private/templates/note.md", tmp_path)

    assert (library.vault, library.sensitivity) == ("library", "library")
    assert (private.vault, private.sensitivity) == ("private", "private")


def test_private_vault_is_owner_only(tmp_path: Path) -> None:
    main(["--home", str(tmp_path), "init"])
    (tmp_path / "private").chmod(0o755)

    main(["--home", str(tmp_path), "init"])

    assert stat.S_IMODE((tmp_path / "private").stat().st_mode) == 0o700
