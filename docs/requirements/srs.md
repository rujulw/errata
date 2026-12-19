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
