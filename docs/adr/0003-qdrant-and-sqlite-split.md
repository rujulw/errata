# ADR 0003: Qdrant and SQLite split

## status

Accepted.

## context

Search needs keyword matching, vector similarity, source locations, and access
scope. The vaults hold the authoritative Markdown text, while search stores
are rebuilt from that text. A file change must not leave conflicting metadata
in two stores.

## decision

Keep file and chunk identity, paths, provenance, access scope, and searchable
text in SQLite. Use SQLite FTS5 with BM25 for keyword search. Keep embeddings
and stable chunk IDs in Qdrant for vector search. The orchestrator resolves
all candidate IDs against SQLite before reading vault text or returning a
result.

SQLite holds metadata because keyword matches, permission checks, and
citations all need the same source record. SQLite can update that record and
its FTS5 index in one transaction. Putting the metadata in Qdrant payloads
would either make Qdrant the authority for access scope and citations or
duplicate those fields across stores. Duplicated access scope could become
stale after a file changes. Qdrant payloads therefore carry only the IDs
needed to join vector candidates to SQLite records.

## alternatives considered

- Store metadata and searchable text in Qdrant payloads: this would require
  a separate keyword search path or a different text search mechanism, and
  metadata updates could disagree with the FTS5 index.
- Store vectors alongside metadata in SQLite: this would keep one database
  but require a vector search extension instead of the selected Qdrant
  service.
- Copy full metadata into both stores: file changes would require coordinated
  updates across two stores without a shared transaction.

## consequences

- Search merges keyword and vector candidate IDs, then resolves their source
  records and access scope in SQLite.
- An interrupted index update can leave stale Qdrant candidates. Resolution
  against SQLite prevents an unmatched ID from becoming a returned passage.
- SQLite and Qdrant remain rebuildable from the vault Markdown. Vector search
  requires the Qdrant service, while keyword search uses SQLite alone.
