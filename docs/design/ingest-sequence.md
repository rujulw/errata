# ingest sequence

An incoming file is checked against the vault template paths before it enters
the document pipeline. A source record identifies the stored original by its
path beneath `sources/`.

```mermaid
sequenceDiagram
    participant Scan as Ingest scan
    participant Pipeline as Ingest pipeline
    participant SQLite as SQLite metadata
    participant Sources as errata.sources.store_original

    Scan->>Pipeline: Candidate file and path
    alt Path is under library/templates/ or private/templates/
        Pipeline-->>Scan: Skip vault template
    else Eligible file
        Pipeline->>Pipeline: Read bytes and compute SHA-256 and size
        Pipeline->>SQLite: Find document by hash
        SQLite-->>Pipeline: Existing record or no match
        alt Hash already recorded
            Pipeline-->>Scan: Unchanged or renamed duplicate, no write
        else New hash
            Pipeline->>Sources: store_original(file, sources/)
            Sources-->>Pipeline: Immutable stored path
            Pipeline->>Pipeline: Determine file type and ingest time
            Pipeline->>SQLite: Insert hash, stored path, type, size, ingest time
            SQLite-->>Pipeline: Document record
            Pipeline-->>Scan: New document ready for later processing
        end
    end
```

Duplicate detection uses the file bytes, so a new name or a new save with the
same bytes does not create another document record. `store_original` owns the
copy into `sources/`; the ingest pipeline does not write original bytes.
