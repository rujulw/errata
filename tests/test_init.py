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
