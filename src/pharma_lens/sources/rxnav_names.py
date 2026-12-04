"""Drug names the local RxNorm file can't match, looked up through the RxNav API.

The local RxNorm file is the US prescribable subset. It lacks British and INN names
(paracetamol, lignocaine), medicines not sold in the US or since withdrawn (flunarizine,
voxelotor), and many salt names (tiotropium bromide). RxNav's name search covers every
vocabulary in the full RxNorm release.

Two kinds of names are looked up:
  Indian names (NLEM, NPPA), split here into ingredient parts and spellings to try, because
  they write combinations as "Amoxicillin (A) + Clavulanic acid (B)"
  FAERS and Part D names the last dbt build left without an exact local match, read from
  the int_rxnav__names_to_look_up view in the warehouse (skipped if there's no build yet)

Seeds, all kept in Git:
  india_name_corrections.csv  hand-kept fixes for typos and missing spaces in the PDFs' text
  india_name_parts.csv        every Indian name split into parts and candidate spellings
                              (rebuilt on each run, no API calls)
  rxnav_name_search.csv       RxNav's answer for each name (cached, looked up once)
"""

import csv
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import duckdb

from ..paths import lake_dir, warehouse_path
from .rxnorm_history import API, SEEDS, WORKERS, _appender, _read, _Throttle

CORRECTIONS = SEEDS / "india_name_corrections.csv"
PARTS = SEEDS / "india_name_parts.csv"
SEARCH_CACHE = SEEDS / "rxnav_name_search.csv"
PART_FIELDS = ["medicine", "part_no", "candidate_no", "candidate"]
SEARCH_FIELDS = ["candidate", "rxcui", "ingredient_rxcui", "ingredient_name", "looked_up_on"]

LABEL = re.compile(r"\(\s*[a-c]\s*\)", re.IGNORECASE)  # (A) (B) (C) after each ingredient
BRACKETED_COMBINATION = re.compile(r"\[([^\]]*\+[^\]]*)\]")  # Co-trimoxazole [X (A) + Y (B)]
PARENTHESES = re.compile(r"\(([^()]*)\)")
ABBREVIATION = re.compile(r"^[A-Z0-9\- ]{1,8}$")  # (TDF), (DEC), (2- PAM): not names
ALTERNATIVES = re.compile(r"/|\s\u2013\s")  # "Glycerin/glycerol", "Oxygen (en dash) Liquid Medical Oxygen"


def clean_medicine(text: str) -> str:
    """The medicine name as the staging models show it: footnote marks (* and #) removed."""
    return re.sub(r"[*#]+", "", text).strip()


def _tidy(text: str) -> str:
    text = re.sub(r"(\w)-\s+(\w)", r"\1-\2", text)  # "D- Penicillamine" -> "D-Penicillamine"
    return re.sub(r"\s+", " ", text).strip(" ,;.")


def _candidates(part: str) -> list[str]:
    """Spellings to try for one ingredient, best first: the text as written, without its
    bracketed note, each name inside brackets or either side of a slash, then the INN
    spelling of British "sulph" names. A bracketed abbreviation is never tried alone."""
    found = [_tidy(part), _tidy(PARENTHESES.sub(" ", part))]
    for inner in PARENTHESES.findall(part):
        if not ABBREVIATION.match(inner.strip()):
            found.append(_tidy(inner))
    for text in list(found):
        if ALTERNATIVES.search(text) and "(" not in text:
            found.extend(_tidy(side) for side in ALTERNATIVES.split(text))
    found.extend(re.sub(r"sulph", "sulf", text, flags=re.IGNORECASE) for text in list(found))
    unique = []
    for text in found:
        if text and text.lower() not in {u.lower() for u in unique}:
            unique.append(text)
    return unique


def split_name(name: str, corrections: list[tuple[str, str]]) -> list[list[str]]:
    """'Amoxicillin (A) + Clavulanic acid (B)' -> [['Amoxicillin'], ['Clavulanic acid']]."""
    text = clean_medicine(name)
    for wrong, right in corrections:
        text = text.replace(wrong, right)
    combination = BRACKETED_COMBINATION.search(text)
    if combination:
        text = combination.group(1)
    text = LABEL.sub(" ", text)
    parts = [p for p in re.split(r"\s*\+\s*|\s+-\s+", text) if _tidy(PARENTHESES.sub(" ", p))]
    return [_candidates(p) for p in parts]


def _medicines() -> list[str]:
    con = duckdb.connect()
    names = set()
    for folder in (lake_dir("nlem") / "*" / "part.parquet", lake_dir("nppa") / "ceiling_prices" / "*" / "part.parquet"):
        rows = con.execute(f"select distinct medicine from read_parquet('{folder.as_posix()}')").fetchall()
        names.update(clean_medicine(r[0]) for r in rows if r[0])
    return sorted(names)


def _warehouse_names() -> list[str] | None:
    """FAERS and Part D names from the last dbt build, or None when there is no build yet."""
    path = warehouse_path()
    if not path.exists():
        return None
    con = duckdb.connect(str(path), read_only=True)
    try:
        return [r[0] for r in con.execute("select candidate from int_rxnav__names_to_look_up").fetchall()]
    except duckdb.CatalogException:
        return None
    finally:
        con.close()


def _search(api: _Throttle, candidate: str) -> list[tuple[str, str, str]] | None:
    """RxNorm concepts with this exact name (after RxNav's normalisation) in any source
    vocabulary, each with its RxNorm ingredients. A concept known only to another
    vocabulary has no ingredients: (rxcui, '', ''). None if RxNav didn't answer, so the
    name is tried again next run instead of being cached as unknown."""
    query = urllib.parse.quote(candidate)
    answer = api.get(f"{API}/rxcui.json?name={query}&allsrc=1&search=2")
    if answer is None:
        return None
    rxcuis = (answer.get("idGroup") or {}).get("rxnormId") or []
    rows = []
    for rxcui in rxcuis:
        related = api.get(f"{API}/rxcui/{urllib.parse.quote(rxcui)}/related.json?tty=IN")
        if related is None:
            return None
        groups = (related.get("relatedGroup") or {}).get("conceptGroup") or []
        ingredients = [(c.get("rxcui", ""), c.get("name", "")) for g in groups for c in g.get("conceptProperties") or []]
        rows.extend((rxcui, i, n) for i, n in ingredients or [("", "")])
    return rows


def _write_sorted(rows: list[dict]) -> None:
    rows = sorted(rows, key=lambda r: (r["candidate"], r["rxcui"], r["ingredient_rxcui"]))
    with SEARCH_CACHE.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SEARCH_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def ingest() -> None:
    corrections = [(r["source_text"], r["corrected_text"]) for r in _read(CORRECTIONS)]
    medicines = _medicines()

    with PARTS.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=PART_FIELDS)
        writer.writeheader()
        candidates = set()
        for medicine in medicines:
            for part_no, spellings in enumerate(split_name(medicine, corrections), 1):
                for candidate_no, candidate in enumerate(spellings, 1):
                    writer.writerow({"medicine": medicine, "part_no": part_no,
                                     "candidate_no": candidate_no, "candidate": candidate})
                    candidates.add(candidate)
    print(f"rxnav-names: {len(medicines):,} Indian names, {len(candidates):,} spellings", flush=True)

    warehouse = _warehouse_names()
    if warehouse is None:
        print("rxnav-names: no dbt build found; FAERS and Part D names skipped", flush=True)
    else:
        print(f"rxnav-names: {len(warehouse):,} FAERS and Part D names from the last build", flush=True)
        candidates.update(warehouse)

    rows = _read(SEARCH_CACHE)
    if warehouse is not None:
        # Drop answers for names no source needs any more, so the seed holds only live names.
        # Only with a build to compare against: without one, FAERS and Part D names would go.
        rows = [row for row in rows if row["candidate"] in candidates]
    _write_sorted(rows)
    cached = {row["candidate"] for row in rows}
    todo = sorted(candidates - cached)
    print(f"rxnav-names: {len(todo):,} to look up ({len(cached):,} already cached)", flush=True)

    api = _Throttle()
    today = date.today().isoformat()
    failed = 0
    handle, writer = _appender(SEARCH_CACHE, SEARCH_FIELDS)
    try:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            answers = pool.map(lambda c: _search(api, c), todo)
            for index, (candidate, answer) in enumerate(zip(todo, answers), 1):
                if answer is None:
                    failed += 1
                    continue
                for rxcui, ingredient_rxcui, ingredient_name in answer or [("", "", "")]:
                    writer.writerow({"candidate": candidate, "rxcui": rxcui, "ingredient_rxcui": ingredient_rxcui,
                                     "ingredient_name": ingredient_name, "looked_up_on": today})
                if index % 100 == 0:
                    handle.flush()
                if index % 500 == 0:
                    print(f"rxnav-names: {index:,}/{len(todo):,}", flush=True)
    finally:
        handle.close()
    _write_sorted(_read(SEARCH_CACHE))
    print(f"rxnav-names: done ({failed:,} names got no answer and will be tried next run)", flush=True)
