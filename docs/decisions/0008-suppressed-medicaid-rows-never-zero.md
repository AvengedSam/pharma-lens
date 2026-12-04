# Suppressed Medicaid rows are never zero

Status: accepted, 4 December 2026.

## Context

Medicaid's State Drug Utilization Data suppresses rows with small counts: every number in the row is blank. About half of all state rows are suppressed. The files also carry a national total row (`XX`) next to the state rows.

## Decision

Suppressed rows stay blank, never zero. Medicaid totals add up the rows that have numbers and are labelled a floor, and the suppressed share is kept next to them for every drug and year. National total rows are left out, so nothing is counted twice. A dbt test checks that suppressed rows carry no numbers.

## Consequences

- Medicaid figures understate the real total, and every view that shows them says so.
