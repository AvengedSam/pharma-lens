"""FDA Adverse Event Reporting System (FAERS) quarterly ASCII files, public domain.

Each quarter is a zip of $-delimited tables. We land the four we use, plus the
list of cases FDA deleted that quarter. Case de-duplication happens in dbt.
"""

import re
import shutil
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

from ..http import download, fetch_text, record_load
from ..land import text_to_parquet
from ..paths import lake_dir, raw_dir

PAGE_URL = "https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html"
ZIP_URL = "https://fis.fda.gov/content/Exports/faers_ascii_{year}q{quarter}.zip"

TABLES = {
    "demo": ["primaryid", "caseid", "caseversion", "i_f_code", "event_dt", "init_fda_dt", "fda_dt",
             "rept_cod", "age", "age_cod", "age_grp", "sex", "occp_cod", "reporter_country", "occr_country"],
    "drug": ["primaryid", "caseid", "drug_seq", "role_cod", "drugname", "prod_ai", "route"],
    "reac": ["primaryid", "caseid", "pt"],
    "outc": ["primaryid", "caseid", "outc_cod"],
}


def discover() -> list[tuple[int, int]]:
    page = fetch_text(PAGE_URL)
    found = {(int(y), int(q)) for y, q in re.findall(r"faers_ascii_(\d{4})q([1-4])\.zip", page, re.IGNORECASE)}
    return sorted(found)


def _safe_member(name: str) -> PurePosixPath | None:
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or not path.name:
        return None
    return path


def _extract(archive: zipfile.ZipFile, member: str, target):
    """Copy one member to a path we choose; the archive's own path is never used."""
    with archive.open(member) as source, open(target, "wb") as out:
        shutil.copyfileobj(source, out)


def _land(src, dest, **kwargs) -> int:
    try:
        return text_to_parquet(src, dest, **kwargs)
    except Exception:  # older quarters can carry non-UTF-8 bytes
        return text_to_parquet(src, dest, encoding="latin-1", **kwargs)


def ingest_quarter(year: int, quarter: int, keep_raw: bool = False) -> None:
    label = f"{year}Q{quarter}"
    url = ZIP_URL.format(year=year, quarter=quarter)
    raw = raw_dir("faers")
    zip_path = raw / f"faers_ascii_{year}q{quarter}.zip"
    print(f"faers {label}: downloading")
    info = download(url, zip_path)
    work = raw / f"work_{year}q{quarter}"
    work.mkdir(exist_ok=True)
    suffix = f"{year % 100:02d}q{quarter}.txt"
    try:
        with zipfile.ZipFile(zip_path) as archive:
            members = [(m, p) for m in archive.namelist() if (p := _safe_member(m)) is not None]
            for table, keep in TABLES.items():
                matches = [m for m, p in members if p.name.lower() == f"{table}{suffix}"]
                if len(matches) != 1:
                    raise RuntimeError(f"faers {label}: expected one {table} file, found {matches}")
                text = work / f"{table}.txt"
                _extract(archive, matches[0], text)
                dest = lake_dir("faers") / table / f"quarter={label}" / "part.parquet"
                rows = _land(text, dest, delim="$", quote="", keep=keep, constants={"_quarter": label})
                record_load(f"faers_{table}", period=label, url=url, file=PurePosixPath(matches[0]).name,
                            bytes=info["bytes"], sha256=info["sha256"], rows=rows)
                print(f"faers {label}: {table} {rows:,} rows")
            deleted = [m for m, p in members if p.parts[0].lower() == "deleted" and p.name.lower().endswith(".txt")]
            for index, member in enumerate(deleted):
                text = work / f"deleted_{index}.txt"
                _extract(archive, member, text)
                dest = lake_dir("faers") / "deleted" / f"quarter={label}" / f"part{index}.parquet"
                rows = _land(text, dest, delim="$", quote="", header=False, names=["caseid"],
                             constants={"_quarter": label})
                record_load("faers_deleted", period=label, url=url, file=PurePosixPath(member).name,
                            bytes=info["bytes"], sha256=info["sha256"], rows=rows)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if not keep_raw:
        zip_path.unlink()


def _landed(year: int, quarter: int) -> bool:
    label = f"{year}Q{quarter}"
    return all((lake_dir("faers") / table / f"quarter={label}" / "part.parquet").exists() for table in TABLES)


def ingest(start: tuple[int, int], end: tuple[int, int] | None = None, keep_raw: bool = False,
           force: bool = False, workers: int = 4) -> None:
    wanted = [(y, q) for y, q in discover() if (y, q) >= start and not (end and (y, q) > end)]
    todo = [(y, q) for y, q in wanted if force or not _landed(y, q)]
    for y, q in sorted(set(wanted) - set(todo)):
        print(f"faers {y}Q{q}: already landed, skipped")
    # FDA's server is slow per connection, so fetch a few zips at once, then land them in order.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        downloads = {
            (y, q): pool.submit(download, ZIP_URL.format(year=y, quarter=q), raw_dir("faers") / f"faers_ascii_{y}q{q}.zip")
            for y, q in todo
        }
        for (y, q), future in downloads.items():
            future.result()
            ingest_quarter(y, q, keep_raw)
