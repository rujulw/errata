# ADR 0004: Privacy boundary in code

## status

Accepted.

## context

The `library` vault contains ingested documents and the `private` vault
contains personal notes. MCP clients can request searches, cited passages,
and permitted note writes. Keyword and vector search can both find private
content, so their results need the same access check.

## decision

Enforce access in the orchestrator using the caller's granted scope and the
source access scope stored in SQLite. Treat SQLite and Qdrant search results
as candidate IDs. Resolve each candidate in SQLite and check its scope
before reading vault text or returning a passage, citation, or metadata to
the MCP client. Reject private access when a caller has no matching grant.
Check a note write before changing the `private` vault. The MCP server
exposes only operations that use these checks.

Authorization is deterministic code. Search ranking, generated text, and
client-supplied filters do not decide whether content is visible.

## alternatives considered

- Put privacy instructions in a prompt: instructions cannot prevent a tool
  from returning restricted source text or metadata.
- Rely on Qdrant payload filters: SQLite FTS5 results and direct vault reads
  would still need checks, and Qdrant metadata could lag behind SQLite.
- Let each MCP client filter results: a client would receive private content
  before applying its own filter.

## consequences

- Every retrieval path must pass through the same permission check before
  vault content or source details leave the orchestrator.
- Missing grants deny private reads and writes. A stale or unknown candidate
  ID cannot bypass the SQLite scope check.
- Permission behavior can be tested with synthetic `library` and `private`
  fixtures without depending on search ranking.
