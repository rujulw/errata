# ADR 0001: Markdown as source of truth

## status

Accepted.

## context

Imported documents and personal notes need a readable text form for search,
citations, and direct editing. Search stores are rebuildable indexes.

## decision

Keep imported originals unchanged in `sources/`. Convert their searchable text
to Markdown in the `library` vault. Keep personal notes as Markdown in the
`private` vault. Vault Markdown is authoritative for indexed text and cited
passages; the originals remain authoritative for re-parsing imported files.
Rebuild SQLite and Qdrant from the vaults.

## alternatives considered

- Store canonical text in SQLite: editing and inspecting notes would require a
  database interface, and citations would depend on database records.
- Index originals directly without a Markdown vault: each rebuild would need
  to parse the originals before text search, and cited text could change with
  a parser upgrade.

## consequences

- Vault files remain readable without the search services. Personal notes can
  be edited with ordinary Markdown tools.
- The ingestion path must keep each library file tied to its immutable
  original. Re-parsing can change library text and require reindexing.
- Index loss does not remove source text or personal notes.
