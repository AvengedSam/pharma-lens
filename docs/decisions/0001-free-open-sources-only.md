# Free, open and reusable sources only

Status: accepted, 4 December 2026.

## Context

There's a lot of drug data, but much of it can't be used here. Indian and global sales data (IQVIA, Pharmarack) is paid. Jan Aushadhi product prices and CDSCO quality alerts need written permission to reuse. The MedDRA grouping hierarchy is licensed, WHO ATC classes have unclear reuse terms, and India's own side effect reports (PvPI) aren't public.

## Decision

Use only sources that are free, openly available and allow reuse. A source that needs permission is dropped: no permission requests, and nothing worked around. Each source is credited the way its terms ask, on the live page, in the report and in the README.

## Consequences

- Anyone can rebuild the whole project from the README, and it costs nothing to run.
- There's no drug-level sales data for India, because none is free. The India lens is essential medicine status, ceiling prices, government generic store sales and a production index instead.
- Drugs aren't grouped into classes.
