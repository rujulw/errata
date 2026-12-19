"""Create the local vault layout."""

from pathlib import Path

_DOCUMENT_TEMPLATE = """# Document title

Source: [source path]

"""
_NOTE_TEMPLATE = """# Note title

"""


def initialize(root: Path) -> None:
    """Create the vaults, source directory, and starter templates at root."""
    library = root / "library"
    private = root / "private"
    sources = root / "sources"

    for directory in (library, private, sources):
        directory.mkdir(parents=True, exist_ok=True)

    for vault, name, content in (
        (library, "document.md", _DOCUMENT_TEMPLATE),
        (private, "note.md", _NOTE_TEMPLATE),
    ):
        templates = vault / "templates"
        templates.mkdir(exist_ok=True)
        try:
            with (templates / name).open("x", encoding="utf-8") as file:
                file.write(content)
        except FileExistsError:
            pass
