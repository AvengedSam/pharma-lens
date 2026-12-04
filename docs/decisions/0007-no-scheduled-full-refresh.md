# No scheduled full refresh

Status: accepted, 4 December 2026.

## Context

A full build downloads about 10 GB (Medicaid, FAERS and RxNorm), reads Gazette PDFs, and sends names RxNorm can't match to RxNav, whose answers are saved as dbt seeds. The sources publish quarterly or yearly.

## Decision

The full build runs on my machine when a source publishes something new, and the new serve files are committed. CI runs on every push: it parses the dbt project and tests the published files (unique keys, every drug known, under 1,000 side effect terms, PRR recomputes, match rates above their floors). Part D downloads stay on GitHub Actions (decision 5).

## Consequences

- The published files are as fresh as the last build. The Data quality page shows each source's latest period, so it's visible when a source is behind.
- CI stays fast and needs no downloads.
