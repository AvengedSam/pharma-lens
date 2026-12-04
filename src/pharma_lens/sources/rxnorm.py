"""RxNorm Current Prescribable Content: NLM's monthly release that needs no UMLS login.

"This product uses publicly available data from the U.S. National Library of
Medicine (NLM), National Institutes of Health, Department of Health and Human
Services; NLM is not responsible for the product and does not endorse or
recommend this or any other product."
"""

import re
import shutil
import zipfile
from datetime import datetime
from pathlib import PurePosixPath

from ..http import download, fetch_text, record_load
from ..land import text_to_parquet
from ..paths import lake_dir, raw_dir

FILES_PAGE = "https://www.nlm.nih.gov/research/umls/rxnorm/docs/rxnormfiles.html"
ZIP_PATTERN = re.compile(r"https://download\.nlm\.nih\.gov/rxnorm/RxNorm_full_prescribe_(\d{8})\.zip")

# RRF files have no header and end every line with a pipe, hence the trailing column.
TABLES = {
    "rxnconso": ["rxcui", "lat", "ts", "lui", "stt", "sui", "ispref", "rxaui", "saui", "scui", "sdui",
                 "sab", "tty", "code", "str", "srl", "suppress", "cvf", "trailing"],
    "rxnrel": ["rxcui1", "rxaui1", "stype1", "rel", "rxcui2", "rxaui2", "stype2", "rela", "rui", "srui",
               "sab", "sl", "dir", "rg", "suppress", "cvf", "trailing"],
    "rxnsat": ["rxcui", "lui", "sui", "rxaui", "stype", "code", "atui", "satui", "atn", "sab", "atv",
               "suppress", "cvf", "trailing"],
}


def discover() -> tuple[str, str]:
    """Latest release: (url, release date as YYYY-MM-DD)."""
    page = fetch_text(FILES_PAGE)
    releases = {datetime.strptime(stamp, "%m%d%Y").date(): url
                for url, stamp in ((m.group(0), m.group(1)) for m in ZIP_PATTERN.finditer(page))}
    if not releases:
        raise RuntimeError("No RxNorm prescribable release found on the files page.")
    latest = max(releases)
    return releases[latest], latest.isoformat()


def ingest(keep_raw: bool = False) -> None:
    url, release = discover()
    zip_path = raw_dir("rxnorm") / PurePosixPath(url).name
    print(f"rxnorm {release}: downloading")
    info = download(url, zip_path)
    work = raw_dir("rxnorm") / "work"
    work.mkdir(exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path) as archive:
            for table, names in TABLES.items():
                members = [m for m in archive.namelist()
                           if PurePosixPath(m.replace("\\", "/")).name.lower() == f"{table}.rrf"]
                if len(members) != 1:
                    raise RuntimeError(f"rxnorm: expected one {table}.rrf, found {members}")
                text = work / f"{table}.rrf"
                with archive.open(members[0]) as source, open(text, "wb") as out:
                    shutil.copyfileobj(source, out)
                dest = lake_dir("rxnorm") / table / "part.parquet"
                rows = text_to_parquet(text, dest, delim="|", quote="", header=False, names=names,
                                       keep=[n for n in names if n != "trailing"],
                                       constants={"_release": release})
                record_load(f"rxnorm_{table}", period=release, url=url, file=PurePosixPath(members[0]).name,
                            bytes=info["bytes"], sha256=info["sha256"], rows=rows)
                print(f"rxnorm {release}: {table} {rows:,} rows")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if not keep_raw:
        zip_path.unlink()
