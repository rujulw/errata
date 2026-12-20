# requirements specification

The `library` vault holds searchable Markdown derived from originals in `sources/`. The `private` vault holds personal Markdown notes.

## vault

### US-VLT-01: separate document and note vaults

A user can keep ingested documents in the `library` vault and personal notes in the `private` vault.

Acceptance criteria:

- Both vaults are local directories with independently configured paths.
- A file indexed from either vault retains its vault name and path in its source record.
- Markdown files in both vaults remain readable by an Obsidian-style editor, including existing frontmatter and wiki links.

### US-VLT-02: preserve source files

A user can retain the original document alongside its searchable representation.

Acceptance criteria:

- Ingestion reads originals from `sources/` without changing their bytes, names, or locations.
- An indexed document records the path of its original under `sources/`.
- Generated index data is stored outside `sources/`.

### US-VLT-03: edit personal notes directly

A user can edit a Markdown note in the `private` vault with a normal file editor.

Acceptance criteria:

- A new or changed Markdown note becomes searchable after indexing.
- Indexing does not rewrite the note or replace its frontmatter, links, or text.
- A removed note no longer appears in search results after the next index update.

## ingestion

### US-ING-01: discover local documents

A user can add a document under `sources/` and have it enter the ingestion queue.

Acceptance criteria:

- A scan finds supported files in nested directories under `sources/`.
- A running watcher detects newly added or changed supported files.
- A scan at startup finds supported files added while the watcher was stopped.

### US-ING-02: extract document content

A user can search text from PDF, DOCX, PPTX, Markdown, and plain text files.

Acceptance criteria:

- Each supported format yields readable text for a synthetic fixture containing a known phrase.
- Extracted text retains page, slide, or heading locations when the source format provides them.
- An unsupported or unreadable file receives a recorded error and does not stop other files from being ingested.

### US-ING-03: index passages with provenance

A user can find a passage from a long document and locate it in the original.

Acceptance criteria:

- Extracted text is split into searchable passages with its original source path and the `library` vault name.
- Each passage retains an available page, slide, or heading location.
- A passage identifier remains stable when the source bytes and extraction settings are unchanged.

### US-ING-04: update indexes without duplicate passages

A user can re-run ingestion after files change without accumulating stale results.

Acceptance criteria:

- Reprocessing an unchanged file creates no additional source records or passages.
- Changing a file replaces its old passages in the index with passages from the current bytes.
- Removing a file from `sources/` removes its passages from search results after the next scan, without the application deleting any other source file.

## retrieval

### US-RET-01: search by terms and meaning

A user can find relevant passages using exact terms or a differently worded query.

Acceptance criteria:

- Search combines SQLite FTS5/BM25 matches with matches from the local vector index.
- A query returns ranked passages and permits a caller to set the maximum result count.
- A fixture with an exact term and a separate paraphrase returns the matching passages through the respective retrieval paths.

### US-RET-02: narrow search by source

A user can limit retrieval to a vault or a document path.

Acceptance criteria:

- A `library` filter returns no `private` passages, and a `private` filter returns no `library` passages.
- A document path filter returns passages only from that document.
- A query with no matches returns an empty result set.

### US-RET-03: inspect evidence for a result

A user can open the source behind a retrieved passage.

Acceptance criteria:

- Every result includes an existing source path, vault name, passage text, and available page, slide, or heading location.
- A citation points to the same source and location as its retrieved passage.
- Results with the same filename in different directories retain distinct paths.

### US-RET-04: answer from retrieved evidence

A user can ask a question and see which retrieved passages support the answer.

Acceptance criteria:

- An answer cites only passages returned for that query.
- Each citation resolves to a source path and passage location recorded by ingestion.
- When retrieval returns no passages, the response states that the available sources do not answer the question.

## memory

### US-MEM-01: save a claim with its source

A user can save a claim for later recall from a passage in either vault.

Acceptance criteria:

- A saved claim records its text, vault, source path, and available page, slide, or heading location.
- The claim can be traced to the passage that supports it.
- Saving the same claim from the same passage again does not create a duplicate active claim.

### US-MEM-02: correct an outdated claim

A user can replace an outdated claim with a correction supported by newer evidence.

Acceptance criteria:

- The correction links to the earlier claim and records its own supporting passage.
- The earlier claim and its source remain available in the correction history.
- A current-memory query returns the correction without presenting the earlier claim as current.

### US-MEM-03: recall current claims with evidence

A user can recall saved claims relevant to a question and inspect their evidence.

Acceptance criteria:

- Recall returns current claims with their source paths, vault names, and available passage locations.
- Recall respects the same vault access policy as retrieval.
- A query with no matching current claims returns an empty result set.

## privacy

### US-PRV-01: restrict access to the private vault

A user can control which local callers may access the `private` vault through errata.

Acceptance criteria:

- A caller without an explicit `private` grant cannot retrieve or answer from private passages, or read or change claims sourced from them.
- Omitting a vault selection does not grant access to `private` content.
- Access checks run in the application for every entry point, including MCP tools, regardless of caller-supplied filters.

### US-PRV-02: keep personal content on the machine

A user can index and query personal notes without sending their content to an external service.

Acceptance criteria:

- Parsing, embedding, indexing, retrieval, and memory operations on `private` content use local components.
- These operations make no outbound request containing private note text, passages, or embeddings.
- A local MCP response containing private content requires the caller's explicit `private` grant.

## mcp access

### US-MCP-01: search and answer through MCP

A user can use a local MCP client to search the vaults and ask questions about their contents.

Acceptance criteria:

- The MCP server exposes discoverable search and question-answering tools through the official MCP Python SDK.
- Search and answers use the same retrieval results, citations, and vault access checks as other entry points.
- A denied vault request returns an error without private passage text or source paths.

### US-MCP-02: manage memory through MCP

A user can save, correct, and recall claims through a local MCP client.

Acceptance criteria:

- MCP tools expose claim saving, correction, and recall with source references in their responses.
- A correction made through MCP has the same current-claim and history behavior as a correction made outside MCP.
- MCP memory tools apply the same vault access checks to both the claim and its supporting passage.

## non-functional requirements

### NFR-01: private content stays local

Parsing, embedding, indexing, retrieval, and memory operations on the `private` vault make zero outbound requests to non-loopback addresses. Private note bytes, extracted passages, embeddings, and source paths remain on the machine during these operations. The MCP server accepts local connections only.

Verification: run each operation against synthetic private notes while recording outbound connections and requests. The count of non-loopback requests is zero. A request from a caller without a `private` grant returns no private text, embedding, or path.

### NFR-02: indexes can be rebuilt from sources

Deleting the generated SQLite and Qdrant indexes and reindexing the same `sources/` originals and vault Markdown files with the same configuration restores all indexed source records and passages. No generated index is required as input to the rebuild.

Verification: record the source paths, vault names, passage texts, and available locations after indexing synthetic fixtures. Delete the generated indexes, rebuild them, and compare those fields as sets. The sets are equal, and every fixture passage is searchable again. Source file hashes are unchanged.

### NFR-03: retrieval recall at five

Recall@5 is at least 0.80 on a frozen synthetic evaluation set of at least 40 queries, with at least 20 exact-term queries and 20 paraphrase queries. Each query names one expected passage before search results are inspected. A hit occurs when that passage appears among the first five ranked passages; recall@5 is the number of hits divided by the number of queries. Each query type also has recall@5 of at least 0.70.

The 0.80 floor requires at least 32 hits in a 40-query set. Five results are enough to inspect without burying a relevant passage in a long list. The floor permits up to eight misses in the initial local hybrid search while requiring both exact-term and paraphrase retrieval to work. The per-type floor prevents one retrieval path from carrying the overall score alone. Record the evaluation set version, embedding model, index settings, and per-type scores with each run.

### NFR-04: query latency

The p95 latency of a warm search request returning up to five passages is at most 2 seconds on a machine with at least 8 logical CPU cores and 16 GiB RAM, with no GPU required. The benchmark uses a local index of at least 1,000 synthetic passages, a loaded embedding model, and local Qdrant. Run 100 sequential searches by cycling through the frozen evaluation queries. Query latency runs from receipt of the search request through delivery of ranked passages; it excludes startup, ingestion, and answer generation. Sort the 100 durations and use the 95th value as p95. Record the machine, corpus size, model, and durations with the result.

## out of scope

- Cloud synchronization of originals, vaults, indexes, or memory.
- Multi-user accounts, shared vaults, and remote access.
- A mobile application.
