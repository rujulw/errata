# ADR 0002: Docling for parsing

## status

Accepted.

## context

Imported files can contain headings, tables, and page structure that plain
text extraction loses. The `library` vault needs Markdown that can be indexed
and cited while `sources/` retains the original files.

## decision

Use Docling locally to parse supported imported document formats and export
their text as Markdown into `library`. Keep the source path and available page
or section locations so citations can identify the imported document.
Write one library note per Docling layout block. A block retains its table or
formula Markdown and its first page or slide provenance. Fixed token windows
can cut through those structures and join content from different pages. The
resulting passage lacks one reliable page anchor. DOCX blocks without page
provenance use a null page.
Index existing Markdown notes from the vault without converting them again.

## alternatives considered

- Use separate parsers for each format: format-specific extraction would need
  separate handling for structure and Markdown output.
- Extract plain text only: headings and tables would lose their structure,
  which would weaken chunk boundaries and citations.

## consequences

- Parsing adds a substantial local dependency and can take time on complex
  files.
- Conversion failures leave the original available for a later retry.
- A Docling upgrade can change exported Markdown, so affected library files
  and their indexes may need to be rebuilt from the originals.
