"""Index of Industrial Production, pharmaceuticals line, monthly, from MoSPI's open API.

MoSPI's terms allow reuse with attribution. Two series: base 2011-12 (ends March 2026)
and base 2022-23 (from April 2023). Their index levels can't be joined into one line;
compare the year-on-year growth rates, or show each series on its own.
"""

import time
import urllib.parse
from datetime import date

from ..http import fetch_json, record_load
from ..land import rows_to_parquet
from ..paths import lake_dir

API = "https://api.mospi.gov.in/api/iip/getIIPData"
SERIES = {"2011-12": 2021, "2022-23": 2023}  # base year -> first calendar year we keep
FIELDS = ["base_year", "year", "month", "type", "category", "sub_category", "index", "growth_rate"]


def _fetch(base_year: str, years: list[int]) -> list[dict]:
    rows, page = [], 1
    while True:
        query = {"frequency": "Monthly", "base_year": base_year, "type": "Sectoral",
                 "year": ",".join(map(str, years)), "limit": 200, "page": page}
        answer = fetch_json(API + "?" + urllib.parse.urlencode(query), timeout=90)
        rows += answer.get("data") or []
        pages = int((answer.get("meta_data") or {}).get("totalPages") or 1)
        if page >= pages or not answer.get("data"):
            return rows
        page += 1
        time.sleep(1)  # the API is rate limited per address


def ingest() -> None:
    this_year = date.today().year
    for base_year, first_year in SERIES.items():
        rows = _fetch(base_year, list(range(first_year, this_year + 1)))
        pharma = [r for r in rows if "pharmaceutical" in (r.get("sub_category") or "").lower()]
        if not pharma:
            raise ValueError(f"IIP base {base_year}: no pharmaceuticals line in {len(rows)} rows")
        key = base_year.replace("-", "_")
        dest = lake_dir("iip") / f"base={key}" / "part.parquet"
        count = rows_to_parquet([{k: str(r.get(k, "")) for k in FIELDS} for r in pharma], FIELDS, dest,
                                source_file=f"mospi_iip_api_base_{key}.json")
        record_load("iip_pharma", period=base_year, url=API, file=f"base {base_year}", rows=count)
        print(f"iip base {base_year}: {count:,} months")
        time.sleep(1)
