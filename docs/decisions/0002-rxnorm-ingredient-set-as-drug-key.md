# One drug key: the RxNorm ingredient set

Status: accepted, 4 December 2026.

## Context

Nine sources in two countries name drugs differently. Medicaid has product codes (NDCs). Part D and FAERS have names, often shortened, abbreviated or with a device word added. The Indian lists use British and international names, and write combinations their own way. Matching at product level (strength and form) would split drugs that the name-only sources can't tell apart.

## Decision

Every drug gets one key: its RxNorm ingredient ids, sorted and joined with `+` (`83367` is atorvastatin). Product codes and names resolve to that set. A drug RxNorm doesn't have gets a `local:` key from its cleaned name, so it still joins across the Indian sources. Every name that led to a key is kept as an alias (US brand, US generic, Indian name, RxNorm name), which also drives the search box. A match made only after cleaning or completing a name is marked medium confidence.

## Consequences

- Brands fold into their ingredients: Lipitor is atorvastatin.
- A combination is its own drug, separate from each of its ingredients.
- Strength and form are lost at drug level. The Indian facts keep them per formulation.
- The match rate per source and method is published, so the cost of each rule is visible.
