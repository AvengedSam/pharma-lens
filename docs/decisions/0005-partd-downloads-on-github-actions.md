# Part D downloads on GitHub Actions

Status: accepted, 4 December 2026.

## Context

data.cms.gov, where the Medicare Part D files live, doesn't answer from every network, including mine. Other CMS sites and the data.gov catalogue work. GitHub's hosted runners are in the US.

## Decision

A workflow, `Part D download`, runs by hand on GitHub Actions. It downloads the three Part D datasets, lands them as Parquet with the same loader the local pipeline uses, and uploads them as the `partd-lake` artifact. I copy the artifact into the local lake and add its load log lines.

## Consequences

- A Part D refresh is one workflow run and a copy.
- Artifacts expire after 7 days, so the load log, not the artifact, is the record of what was loaded.
