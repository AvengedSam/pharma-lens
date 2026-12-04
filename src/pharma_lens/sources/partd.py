"""Medicare Part D files from data.cms.gov, public domain (U.S. Government Works).

data.cms.gov refuses some networks outside the US, so this runs on GitHub Actions.
Discovery reads the site's DCAT catalogue; if that's blocked, the same entries
come from catalog.data.gov, so the file list can still be checked locally.
"""

import re
import urllib.parse
from pathlib import PurePosixPath

from ..http import SourceBlocked, download, fetch_json, record_load
from ..land import text_to_parquet
from ..paths import lake_dir, raw_dir

CMS_CATALOG = "https://data.cms.gov/data.json"
DATA_GOV_SEARCH = "https://catalog.data.gov/search?q={query}"

DATASETS = {
    # key: (title as published, how many recent years to keep)
    "spending_by_drug": ("Medicare Part D Spending by Drug", 1),  # latest file holds 5 years
    "spending_quarterly": ("Medicare Quarterly Part D Spending by Drug", 1),
    "geography_by_drug": ("Medicare Part D Prescribers - by Geography and Drug", 5),
}
LABEL = re.compile(r"^(?P<title>.+?)\s*:\s*(?P<date>\d{4}-\d{2}-\d{2})$")


def _csv_files(entries: list[dict], title: str) -> dict[str, str]:
    """Period (YYYY-MM-DD) -> CSV URL, for one dataset title, from DCAT entries."""
    files = {}
    for dataset in entries:
        for distribution in dataset.get("distribution", []):
            url = distribution.get("downloadURL", "")
            is_csv = distribution.get("mediaType") == "text/csv" or distribution.get("format", "").upper() == "CSV"
            label = LABEL.match(distribution.get("title") or dataset.get("title", ""))
            if url and is_csv and label and label.group("title").strip() == title:
                files[label.group("date")] = url
    return files


def _catalogue(title: str) -> list[dict]:
    try:
        return fetch_json(CMS_CATALOG, timeout=120)["dataset"]
    except SourceBlocked:
        print("partd: data.cms.gov catalogue blocked here, reading catalog.data.gov instead")
        found = fetch_json(DATA_GOV_SEARCH.format(query=urllib.parse.quote(title)))
        return [result["dcat"] for result in found.get("results", []) if "dcat" in result]


def discover() -> dict[str, dict[str, str]]:
    plan = {}
    for key, (title, keep) in DATASETS.items():
        files = _csv_files(_catalogue(title), title)
        plan[key] = dict(sorted(files.items())[-keep:])
    return plan


def ingest(keep_raw: bool = False) -> None:
    for key, files in discover().items():
        for period, url in files.items():
            csv = raw_dir("partd") / f"{key}_{period}.csv"
            print(f"partd {key} {period}: downloading {url}")
            info = download(url, csv, timeout=300)
            dest = lake_dir("partd") / key / f"period={period}" / "part.parquet"
            rows = text_to_parquet(csv, dest, constants={"_period": period})
            record_load(f"partd_{key}", period=period, url=url, file=PurePosixPath(url).name,
                        bytes=info["bytes"], sha256=info["sha256"], rows=rows)
            print(f"partd {key} {period}: {rows:,} rows")
            if not keep_raw:
                csv.unlink()
