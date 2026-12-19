# note lifecycle

The `status` field describes one note, not the original file in `sources/`.
A note may start as `capture` while its claim awaits review, or as
`established` when the claim is accepted on creation.

```mermaid
stateDiagram-v2
    [*] --> capture: claim recorded for review
    [*] --> established: claim accepted on creation
    capture --> established: claim accepted
    capture --> retired: claim withdrawn before acceptance
    established --> corrected: accepted replacement supersedes this note
    established --> retired: claim withdrawn without replacement
```

An accepted replacement is a separate note with its own `id`, body, and
`sources`. Its `supersedes` list contains the earlier note's `id`. The earlier
note changes from `established` to `corrected` when the replacement is accepted.
A replacement still under review leaves the earlier note `established`.

`corrected` and `retired` notes are excluded from current recall. A corrected
note keeps its original body and source references so a reader can see the
superseded claim, inspect its evidence, and trace why the replacement was made.
Deleting the old text would break that history. Original files under `sources/`
remain unchanged through every note transition.
