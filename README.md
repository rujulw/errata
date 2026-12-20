# errata

[![ci](https://img.shields.io/github/actions/workflow/status/rujulw/errata/ci.yml?branch=development&label=ci)](https://github.com/rujulw/errata/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/rujulw/errata?label=release&color=informational)](https://github.com/rujulw/errata/releases)
[![python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-3120/)
[![license](https://img.shields.io/github/license/rujulw/errata)](LICENSE)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![pyright](https://img.shields.io/badge/types-pyright%20strict-2C6BB0)](https://github.com/microsoft/pyright)

errata is a local knowledge base for documents and notes. The vault layout can
be created with `errata init`.

## initialize vaults

Run `uv run errata init [directory]` to create `library/`, `private/`, and
`sources/` under the chosen directory. The directory defaults to the current
working directory. Each vault contains a Markdown starter file in `templates/`
with frontmatter that passes note validation; replace the placeholder `id` with
a new UUID when copying it. `private/` is created owner-only (`0700`).

Run `uv run errata add file.pdf [directory]` to store an original under the
chosen directory's `sources/` tree. The stored path uses the file's SHA-256
digest and lowercase extension. Stored files are read-only; adding the same
bytes and extension again returns the existing path.

## ingest documents

Create a data directory and an editable folder for documents:

```sh
uv run errata init ./errata-data
mkdir -p ./errata-data/incoming
uv run errata watch ./errata-data --folder incoming
```

Place PDF, DOCX, PPTX, Markdown, or plain text files in `incoming/`. The watcher
scans existing files at startup, then checks for changes every second. It
prints the source path and changed and retired chunk counts after each update.
Edits update changed chunks in `index/metadata.sqlite3`; removing a file retires
its chunks. A file that cannot be parsed logs an error, and the watcher keeps
running. Press Ctrl-C to stop it.

Repeat `--folder` to watch more directories. Without `--folder`, the command
watches `sources/` under the data directory. `errata add` stores read-only
originals there; add a new version from an editable file instead of changing a
stored original.

## goals

- Keep original documents and personal notes on the machine.
- Find relevant passages and answer questions with citations to their sources.
- Preserve the evidence and history behind corrections to outdated claims.
- Rebuild search indexes from source files and Markdown vaults.

## four stages

1. Vaults: keep original documents in `sources/`, searchable document Markdown in
   `library`, and personal Markdown notes in `private`. The two vaults have separate
   access rules.
2. Ingestion: detect document changes, extract text, and index passages with source
   paths and available page, slide, or heading locations. Original files remain
   unchanged.
3. Retrieval: combine term and meaning search to find passages. Questions receive
   answers with citations to the retrieved evidence. Local MCP clients use the same
   search and vault access rules.
4. Memory: save claims with their supporting passages and record corrections without
   erasing earlier claims. Recall returns current claims with their sources.

The [requirements specification](docs/requirements/srs.md) defines user stories,
acceptance criteria, measurable targets, and scope exclusions for these stages.

## development checks

install uv and run these from the repository root:

```sh
uv run ruff check
uv run ruff format --check
uv run pyright
uv run pytest
```
