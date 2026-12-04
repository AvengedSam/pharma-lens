# The live page serves its own copy of the files

Status: accepted, 4 December 2026.

## Context

The repo is the source of truth, and Power BI reads the Parquet files from raw.githubusercontent.com. A browser page is different. In a test, raw GitHub served byte ranges and the right CORS header, but refused CORS preflight requests, and a "last N bytes" range (the usual way to read a Parquet footer) failed from another site.

## Decision

The live page is a static site on Vercel. At deploy time the build copies `serving/*.parquet` into the site, so the page reads its files from its own address and CORS never applies. DuckDB-WASM (pinned to 1.32.0) runs the queries in the browser and reads each file with range requests only; the fallback that downloads a whole file is switched off. Charts use Observable Plot (pinned to 0.6.19). Both load from jsDelivr.

## Consequences

- No server and no cost, and the page never sleeps.
- A drug page reads only the footer and the row groups holding that drug. The serve files are sorted by drug key to make this work.
- Each deploy is a snapshot of `serving/` at that commit.
- Browsers don't cache the data files (`Cache-Control: no-store`). With caching on, Chrome gave DuckDB bad bytes for a range it had cached, and the page failed after a reload. So each visit reads its ranges again from Vercel's CDN.
