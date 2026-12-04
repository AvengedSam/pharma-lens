# Signals by PRR with the Evans rule

Status: accepted, 4 December 2026.

## Context

FAERS holds voluntary reports, not a count of who took a drug, so a side effect's rate can't be measured. The standard screen is disproportionality: is a side effect reported more often with this drug than with all others? The common measures are PRR, the reporting odds ratio, and Bayesian ones (information component, EBGM).

## Decision

Use PRR with the Evans (2001) rule: PRR at least 2, chi-square at least 4 (with Yates' correction) and at least 3 cases. Each FAERS case counts once, in its latest version, with deleted cases removed. A drug counts when a report names it as a primary or secondary suspect. Cases run from 2021 Q1.

dbt computes PRR. A dbt test and a CI test recompute it from the published counts, and the Power BI model recomputes it in DAX.

## Consequences

- The rule is simple to explain and to check by hand.
- It inherits the known weaknesses of report data: publicity drives reporting, a drug's own disease shows up as its side effect, and anyone can file a report. Every safety view says a signal is not proof and not medical advice.
