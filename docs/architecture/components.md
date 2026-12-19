# Components

The diagram describes the planned local system. Markdown in the `library` and
`private` vaults is the searchable text source. Originals in `sources/` remain
unchanged. SQLite and Qdrant can be rebuilt from those files.

```mermaid
flowchart LR
    subgraph files[Durable files]
        sources["sources/<br/>immutable originals"]
        library["library/<br/>document Markdown vault"]
        private["private/<br/>personal Markdown vault"]
    end

    subgraph pipeline[Ingestion and indexing]
        ingest["Ingest<br/>watch, hash, deduplicate, parse with Docling"]
        indexer["Indexer<br/>chunk and synchronize"]
        embeddings["Local embeddings"]
    end

    subgraph stores[Rebuildable stores]
        sqlite["SQLite<br/>metadata, provenance, access scope, FTS5"]
        qdrant["Qdrant<br/>vectors and chunk IDs"]
    end

    subgraph access[Client access]
        mcp["MCP server"]
        orchestrator["Orchestrator<br/>search, permission checks, citations"]
    end

    sources --> ingest --> library
    library --> indexer
    private --> indexer
    indexer --> sqlite
    indexer --> embeddings --> qdrant
    mcp --> orchestrator
    orchestrator --> sqlite
    orchestrator --> qdrant
    orchestrator -- "authorized reads" --> library
    orchestrator -- "authorized reads and writes" --> private
```

SQLite owns file and chunk identity, paths, provenance, access scope, and the
text needed for FTS5 search. These fields are queried together for keyword
search, permission checks, and citations. Keeping them in SQLite allows one
transaction to update metadata and the keyword index. Qdrant holds vectors
with stable chunk IDs for similarity search; copying the full metadata into
Qdrant payloads would create a second copy that could disagree with SQLite
after a file changes. The orchestrator resolves candidate IDs against SQLite
before returning content.
