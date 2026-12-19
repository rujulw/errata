# Data flow

## Ingestion

The ingest path converts originals into Markdown in `library`. Personal notes
enter through `private`. The indexer reads both vaults and writes rebuildable
search data.

```mermaid
flowchart LR
    sources["sources/<br/>original files"] --> detect["Watch, hash, deduplicate"]
    detect --> parse["Docling parsing"]
    parse --> library["library/<br/>Markdown"]
    library --> index["Chunk and index"]
    private["private/<br/>Markdown notes"] --> index
    index --> sqlite["SQLite<br/>metadata and FTS5 text"]
    index --> embed["Local embeddings"]
    embed --> qdrant["Qdrant<br/>vectors and chunk IDs"]
```

## Retrieval and note writes

The MCP server passes the caller's request to the orchestrator. Search uses
SQLite FTS5 and Qdrant vectors. SQLite resolves candidate IDs to source paths,
access scope, and citation locations. The orchestrator checks the caller's
permission before reading a matching vault file or returning its content. A
permitted note write goes to `private` and is picked up by the indexer.

```mermaid
flowchart LR
    client["MCP client"] --> mcp["MCP server"]
    mcp --> orchestrator["Orchestrator"]
    orchestrator -- "keyword search" --> sqlite["SQLite<br/>FTS5 and metadata"]
    orchestrator -- "vector search" --> qdrant["Qdrant<br/>chunk IDs"]
    sqlite --> candidates["Candidate IDs and source records"]
    qdrant --> candidates
    candidates --> gate["Code permission check<br/>against SQLite access scope"]
    gate -- "permitted source paths" --> vaults["library/ or private/<br/>Markdown"]
    vaults --> cited["Cited passages"]
    cited --> mcp
    orchestrator -- "authorized note write" --> private["private/<br/>Markdown note"]
```

Qdrant results are candidate IDs, not permission decisions. The permission
check applies to keyword and vector candidates before source text reaches an
MCP client. Citations refer to vault files, which remain available when the
indexes are rebuilt.
