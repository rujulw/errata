# errata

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
