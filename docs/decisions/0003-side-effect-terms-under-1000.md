# Side effect names under 1,000 terms

Status: accepted, 4 December 2026.

## Context

FAERS reaction names are MedDRA preferred terms, published by FDA as public domain. MedDRA's own statement is written for subscribers. Its closest rule for a project like this one lets a publication use terms as examples if it stays under 1,000 terms, shows no hierarchy, and carries two credit lines from ICH.

## Decision

Publish only the 950 most reported terms, as plain names, with no codes and no grouping. ICH's two credit lines appear on the live page, in the report and in the README. A dbt test and a CI test both fail the build if the published files ever hold 1,000 terms.

## Consequences

- Rarer side effects don't appear anywhere in the published files.
- PRR still uses every case in its counts, so the published numbers are the same as they would be with all terms.
