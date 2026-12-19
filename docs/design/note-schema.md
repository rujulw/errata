# note frontmatter schema

Every note in `library/` or `private/` starts with YAML frontmatter delimited by
`---` lines. The body remains ordinary Markdown. All six fields below are
required, including empty lists. A missing `sensitivity` is invalid; the
validator must never infer a tier from the vault path.

| Field | Type | Contract |
| --- | --- | --- |
| `id` | string | Canonical lowercase UUID, stable across edits and unique across both vaults. |
| `vault` | string | `library` or `private`; must match the vault containing the file. |
| `sensitivity` | string | `public`, `library`, or `private`; no implicit default. |
| `sources` | list of source references | Required list. An empty list means the note has no cited original. |
| `status` | string | `capture`, `established`, `corrected`, or `retired`. |
| `supersedes` | list of strings | Required list of earlier note IDs replaced by this note. Empty for a note with no predecessor. |

## sensitivity and placement

| Tier | Meaning |
| --- | --- |
| `public` | Content explicitly suitable for unrestricted local retrieval and sharing. |
| `library` | Content from the document collection, available through library access. |
| `private` | Personal content; reading or writing through errata requires an explicit private grant. |

`library` notes may use `public` or `library`. Notes in `private` use `private`.
The tier is part of the note's access scope. Callers cannot gain access by
changing a search filter or by omitting a vault selection. Changing a tier
requires an authorized note edit and reindexing; indexing does not rewrite
frontmatter. Source text copied into a note must fit the note's tier.

## source references

Each item in `sources` has these fields:

| Field | Type | Contract |
| --- | --- | --- |
| `path` | string | Relative path beneath `sources/`, including the filename. Absolute paths and paths that escape `sources/` are invalid. |
| `doc_hash` | string | Lowercase, 64-character SHA-256 hex digest of the original file bytes. |
| `page` | integer or null | One-based page or slide number. Use `null` when the original has no page or slide numbers. |

A reference resolves when its path identifies an existing file under
`sources/` and that file's SHA-256 digest equals `doc_hash`. A numbered `page`
must be positive. The page is a locator within the identified original; it
does not replace the path or hash check. `sources: []` is valid for a firsthand
note without an original document. A `library` note derived from an original
has at least one source reference. Originals stay unchanged in `sources/`;
notes contain references to them, never copies of their bytes.

## status and correction history

`capture` records a claim pending review. `established` records a claim
accepted as current. `corrected` marks an earlier claim replaced by a newer
note. `retired` removes a claim from current recall without a replacement.
The replacement lists the earlier note's `id` in `supersedes`; the earlier
note changes to `corrected`. A corrected note keeps its original body and
source references. Deleting that text would remove the evidence of what was
believed before the correction and prevent a reader from tracing the change.
Current recall excludes `corrected` and `retired` notes.

## example

The example assumes `sources/sample.pdf` has the stated SHA-256 digest. The
digest and content here are illustrative; a real reference must match the
file bytes.

```yaml
---
id: 68f4dd84-6721-4f65-a886-cdd480f70d25
vault: library
sensitivity: library
sources:
  - path: sample.pdf
    doc_hash: 0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    page: 2
status: established
supersedes: []
---
```

The Markdown body follows the closing delimiter. A personal note with no
original uses `vault: private`, `sensitivity: private`, and `sources: []`.
