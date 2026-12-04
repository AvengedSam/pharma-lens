"""Medicaid State Drug Utilization Data (SDUD): one CSV per year, public domain."""

import re

from ..http import download, fetch_json, record_load
from ..land import text_to_parquet
from ..paths import lake_dir, raw_dir

SEARCH_URL = "https://data.medicaid.gov/api/1/search?fulltext=State%20Drug%20Utilization%20Data&page-size=100"
TITLE = re.compile(r"^State Drug Utilization Data (\d{4})$")


def discover() -> dict[int, dict]:
    """Year -> download URL and modified date, read from the data.medicaid.gov catalogue."""
    results = fetch_json(SEARCH_URL)["results"]
    found = {}
    for item in results.values():
        match = TITLE.match(item.get("title", ""))
        if not match:
            continue
        urls = [d["downloadURL"] for d in item.get("distribution", []) if d.get("downloadURL", "").endswith(".csv")]
        if urls:
            found[int(match.group(1))] = {"url": urls[0], "modified": item.get("modified")}
    return found


def ingest(years: list[int], keep_raw: bool = False, force: bool = False) -> None:
    catalogue = discover()
    for year in years:
        if year not in catalogue:
            print(f"medicaid {year}: not published, skipped")
            continue
        entry = catalogue[year]
        dest = lake_dir("medicaid") / f"year={year}" / "sdud.parquet"
        if dest.exists() and not force:
            print(f"medicaid {year}: already landed, skipped (use --force to reload)")
            continue
        csv = raw_dir("medicaid") / f"sdud_{year}.csv"
        print(f"medicaid {year}: downloading {entry['url']}", flush=True)
        info = download(entry["url"], csv)
        rows = text_to_parquet(csv, dest, constants={"_file_year": str(year)})
        record_load(
            "medicaid_sdud",
            period=str(year),
            url=entry["url"],
            source_modified=entry["modified"],
            file=csv.name,
            bytes=info["bytes"],
            sha256=info["sha256"],
            rows=rows,
            parquet=str(dest.relative_to(lake_dir("medicaid").parent)),
        )
        print(f"medicaid {year}: {rows:,} rows")
        if not keep_raw:
            csv.unlink()
