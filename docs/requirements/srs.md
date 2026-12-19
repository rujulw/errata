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
