"""Validate note frontmatter and references to immutable source files."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Annotated, Literal, Self, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NoteId = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]
DocHash = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
PageNumber = Annotated[int, Field(ge=1)]
Vault = Literal["library", "private"]
Sensitivity = Literal["public", "library", "private"]
Status = Literal["capture", "established", "corrected", "retired"]


def _reject_duplicate_keys(node: yaml.nodes.Node, visited: set[int]) -> None:
    if id(node) in visited:
        raise ValueError("YAML aliases are not allowed in frontmatter")
    visited.add(id(node))
    if isinstance(node, yaml.nodes.MappingNode):
        seen: set[str] = set()
        for key, value in node.value:
            if not isinstance(key, yaml.nodes.ScalarNode):
                raise ValueError("frontmatter keys must be strings")
            if key.value in seen:
                raise ValueError(f"duplicate frontmatter key: {key.value}")
            seen.add(key.value)
            _reject_duplicate_keys(value, visited)
    elif isinstance(node, yaml.nodes.SequenceNode):
        for item in node.value:
            _reject_duplicate_keys(item, visited)


class SourceReference(BaseModel):
    """A path and digest identifying one original under sources/."""

    model_config = ConfigDict(strict=True, extra="forbid")

    path: str
    doc_hash: DocHash
    page: PageNumber | None

    @field_validator("path")
    @classmethod
    def relative_source_path(cls, value: str) -> str:
        parts = value.split("/")
        if (
            not value
            or value.startswith("/")
            or "\\" in value
            or any(part in ("", ".", "..") for part in parts)
        ):
            raise ValueError("source path must stay beneath sources/")
        return value


class NoteFrontmatter(BaseModel):
    """Required fields shared by notes in both vaults."""

    model_config = ConfigDict(strict=True, extra="allow")

    id: NoteId
    vault: Vault
    sensitivity: Sensitivity
    sources: list[SourceReference]
    status: Status
    supersedes: list[NoteId]

    @model_validator(mode="after")
    def tier_matches_vault(self) -> Self:
        if self.vault == "private" and self.sensitivity != "private":
            raise ValueError("private vault notes require private sensitivity")
        if self.vault == "library" and self.sensitivity == "private":
            raise ValueError("library vault notes cannot have private sensitivity")
        return self


def parse_frontmatter(content: str) -> NoteFrontmatter:
    """Read the opening YAML block and validate its fields."""

    lines = content.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("note must start with YAML frontmatter")

    for index, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            block = "".join(lines[1:index])
            # PyYAML leaves compose() untyped; its result is a YAML node or None.
            node = cast(
                yaml.nodes.Node | None,
                yaml.compose(block, Loader=yaml.SafeLoader),  # pyright: ignore[reportUnknownMemberType]
            )
            if node is not None:
                _reject_duplicate_keys(node, set())
            # PyYAML returns a dynamic value because YAML can represent any shape.
            data: object = yaml.safe_load(block)
            if not isinstance(data, dict):
                raise ValueError("frontmatter must be a YAML mapping")
            return NoteFrontmatter.model_validate(data)
    raise ValueError("frontmatter has no closing delimiter")


def validate_note(note_path: Path, repo_root: Path) -> NoteFrontmatter:
    """Validate a vault note and verify each original's path and digest.

    Validation only reads the note. Corrected notes retain their original body
    and source references so the superseded claim remains inspectable.
    """

    root = repo_root.resolve()
    path = note_path.resolve()
    relative = path.relative_to(root)
    if len(relative.parts) < 2 or relative.parts[0] not in ("library", "private"):
        raise ValueError("note must be inside a vault")
    if path.suffix != ".md" or not path.is_file():
        raise ValueError("note must be a Markdown file")

    frontmatter = parse_frontmatter(path.read_text(encoding="utf-8"))
    if frontmatter.vault != relative.parts[0]:
        raise ValueError("frontmatter vault does not match note location")

    source_root = (root / "sources").resolve()
    if not source_root.is_relative_to(root):
        raise ValueError("sources/ must stay beneath the repository root")
    for reference in frontmatter.sources:
        original = (source_root / reference.path).resolve()
        if not original.is_relative_to(source_root) or not original.is_file():
            raise ValueError(f"source does not resolve: {reference.path}")
        with original.open("rb") as source_file:
            digest = hashlib.file_digest(source_file, "sha256").hexdigest()
        if digest != reference.doc_hash:
            raise ValueError(f"source hash does not match: {reference.path}")
    return frontmatter
