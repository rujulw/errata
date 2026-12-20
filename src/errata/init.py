"""Create the local vault layout."""

from pathlib import Path

# Templates carry valid frontmatter so a copied note passes validation once its
# placeholder id is replaced.
_DOCUMENT_TEMPLATE = """---
id: 00000000-0000-0000-0000-000000000000
vault: library
sensitivity: library
sources: []
status: capture
supersedes: []
---

# Document title

Source: [source path]

"""
_NOTE_TEMPLATE = """---
id: 00000000-0000-0000-0000-000000000000
vault: private
sensitivity: private
sources: []
status: capture
supersedes: []
---

# Note title

"""


def initialize(root: Path) -> None:
    """Create the vaults, source directory, and starter templates at root."""
    library = root / "library"
    private = root / "private"
    sources = root / "sources"

    for directory in (library, private, sources):
        directory.mkdir(parents=True, exist_ok=True)
    # Other accounts on the machine should not be able to list or read private notes.
    private.chmod(0o700)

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
