"""Tests for vault initialization."""

from pathlib import Path

from errata.cli import main


def test_init_creates_vaults_sources_and_templates(tmp_path: Path) -> None:
    main(["init", str(tmp_path)])

    assert (tmp_path / "library").is_dir()
    assert (tmp_path / "private").is_dir()
    assert (tmp_path / "sources").is_dir()
    assert (
        (tmp_path / "library/templates/document.md")
        .read_text()
        .startswith("# Document title")
    )
    assert (
        (tmp_path / "private/templates/note.md").read_text().startswith("# Note title")
    )


def test_init_preserves_existing_vault_contents_on_rerun(tmp_path: Path) -> None:
    main(["init", str(tmp_path)])
    library_template = tmp_path / "library/templates/document.md"
    private_template = tmp_path / "private/templates/note.md"
    library_template.write_text("# Custom document\n", encoding="utf-8")
    private_template.write_text("# Custom note\n", encoding="utf-8")
    note = tmp_path / "private/entry.md"
    note.write_text("# Existing entry\n", encoding="utf-8")

    main(["init", str(tmp_path)])

    assert library_template.read_text(encoding="utf-8") == "# Custom document\n"
    assert private_template.read_text(encoding="utf-8") == "# Custom note\n"
    assert note.read_text(encoding="utf-8") == "# Existing entry\n"
    assert (tmp_path / "sources").is_dir()
