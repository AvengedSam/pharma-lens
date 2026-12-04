"""NDCs the current RxNorm release doesn't cover (discontinued products), via the RxNav API.

The API keeps each NDC's history, so an old NDC still resolves to its RxCUI and ingredients.
Answers are cached as dbt seeds in the repo, so each NDC is looked up once, ever.
NLM's limit is 20 requests a second per IP. A few threads share one throttle that keeps us
at 10 a second, because a single thread spends most of its time waiting on the network.
"""

import csv
import json
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import duckdb

from ..http import fetch_json
from ..paths import lake_dir

API = "https://rxnav.nlm.nih.gov/REST"
SEEDS = Path(__file__).resolve().parents[3] / "dbt" / "seeds"
NDC_CACHE = SEEDS / "rxnav_ndc_status.csv"
INGREDIENT_CACHE = SEEDS / "rxnav_rxcui_ingredients.csv"
NDC_FIELDS = ["ndc", "status", "rxcui", "concept_name", "looked_up_on"]
INGREDIENT_FIELDS = ["rxcui", "ingredient_rxcui", "ingredient_name", "term_type", "method", "looked_up_on"]
MIN_INTERVAL = 0.1  # seconds between request starts, across all threads
WORKERS = 16  # each call waits ~1.5 s on the network; the throttle still caps the rate
FLUSH_EVERY = 100


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _appender(path: Path, fields: list[str]):
    """Open a cache for appending. A run that was stopped mid-write can leave half a line at the
    end; cut back to the last full line so the next row doesn't join onto it."""
    if path.exists():
        data = path.read_bytes()
        if data and not data.endswith(b"\n"):
            path.write_bytes(data[: data.rfind(b"\n") + 1])
    new = not path.exists() or path.stat().st_size == 0
    handle = path.open("a", newline="", encoding="utf-8")
    writer = csv.DictWriter(handle, fieldnames=fields)
    if new:
        writer.writeheader()
    return handle, writer


class _Throttle:
    """Hands out request slots MIN_INTERVAL apart, shared by every thread."""

    def __init__(self):
        self.lock = threading.Lock()
        self.next_slot = 0.0

    def _wait_turn(self) -> None:
        with self.lock:
            slot = max(time.monotonic(), self.next_slot)
            self.next_slot = slot + MIN_INTERVAL
        delay = slot - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def get(self, url: str):
        for attempt in range(3):
            self._wait_turn()
            try:
                return fetch_json(url, timeout=30)
            except (OSError, json.JSONDecodeError):
                time.sleep(2 * (attempt + 1))
        return None


def _ndcs_to_look_up() -> list[str]:
    """Medicaid NDCs that the current RxNorm release doesn't list."""
    con = duckdb.connect()
    medicaid = (lake_dir("medicaid") / "*" / "sdud.parquet").as_posix()
    rxnsat = (lake_dir("rxnorm") / "rxnsat" / "part.parquet").as_posix()
    rows = con.execute(f"""
        select distinct lpad(trim(ndc), 11, '0') as ndc
        from read_parquet('{medicaid}', hive_partitioning = false)
        where upper(trim(state)) <> 'XX'
        except
        select atv from read_parquet('{rxnsat}') where sab = 'RXNORM' and atn = 'NDC'
        order by 1
    """).fetchall()
    return [r[0] for r in rows]


def _ensure_method_column(path: Path) -> None:
    """Caches written before the history fallback had no method column; those rows all came
    from related.json."""
    if not path.exists():
        return
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        fields = reader.fieldnames or []
    if "method" in fields:
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=INGREDIENT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "method": "related"})


def _related_ingredients(api: _Throttle, rxcui: str) -> list[tuple[str, str, str]]:
    answer = api.get(f"{API}/rxcui/{urllib.parse.quote(rxcui)}/related.json?tty=IN") or {}
    groups = (answer.get("relatedGroup") or {}).get("conceptGroup") or []
    return [(c.get("rxcui", ""), c.get("name", ""), c.get("tty", ""))
            for g in groups for c in g.get("conceptProperties") or []]


def _history_ingredients(api: _Throttle, rxcui: str) -> list[tuple[str, str, str]]:
    """A retired RxCUI has no relations left, but its history record still names its ingredients."""
    answer = api.get(f"{API}/rxcui/{urllib.parse.quote(rxcui)}/historystatus.json") or {}
    derived = (answer.get("rxcuiStatusHistory") or {}).get("derivedConcepts") or {}
    concepts = derived.get("ingredientConcept") or []
    if isinstance(concepts, dict):
        concepts = [concepts]
    return [(c.get("ingredientRxcui", ""), c.get("ingredientName", ""), "IN") for c in concepts]


def _run(items: list[str], fetch, write_rows, label: str, handle) -> None:
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        answers = pool.map(fetch, items)
        for index, (item, answer) in enumerate(zip(items, answers), 1):
            write_rows(item, answer)
            if index % FLUSH_EVERY == 0:
                handle.flush()
            if index % 1000 == 0:
                print(f"rxnav: {index:,}/{len(items):,} {label}", flush=True)


def ingest() -> None:
    SEEDS.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    api = _Throttle()

    known = {row["ndc"] for row in _read(NDC_CACHE)}
    todo = [ndc for ndc in _ndcs_to_look_up() if ndc not in known]
    print(f"rxnav: {len(todo):,} NDCs to look up ({len(known):,} already cached)", flush=True)
    handle, writer = _appender(NDC_CACHE, NDC_FIELDS)

    def write_status(ndc, answer):
        status = answer.get("ndcStatus") or {}
        writer.writerow({"ndc": ndc, "status": status.get("status") or "NO_ANSWER",
                         "rxcui": status.get("rxcui") or "", "concept_name": status.get("conceptName") or "",
                         "looked_up_on": today})

    try:
        _run(todo, lambda ndc: api.get(f"{API}/ndcstatus.json?ndc={ndc}") or {}, write_status, "NDCs", handle)
    finally:
        handle.close()

    # Ingredients: related.json first; if a retired RxCUI has nothing there, its history record.
    # RxCUIs cached empty before the history fallback existed are retried with history only.
    _ensure_method_column(INGREDIENT_CACHE)
    cached = _read(INGREDIENT_CACHE)
    have = {row["rxcui"] for row in cached}
    found = {row["rxcui"] for row in cached if row["ingredient_rxcui"]}
    tried_history = {row["rxcui"] for row in cached if row["method"] == "history"}
    new = sorted({row["rxcui"] for row in _read(NDC_CACHE) if row["rxcui"]} - have)
    retry = sorted(have - found - tried_history)
    print(f"rxnav: {len(new):,} RxCUIs to resolve to ingredients, {len(retry):,} to retry via history",
          flush=True)

    def resolve(rxcui):
        concepts = _related_ingredients(api, rxcui)
        return ("related", concepts) if concepts else ("history", _history_ingredients(api, rxcui))

    handle, writer = _appender(INGREDIENT_CACHE, INGREDIENT_FIELDS)

    def write_ingredients(rxcui, result):
        method, concepts = result
        for ingredient_rxcui, name, term_type in concepts or [("", "", "")]:
            writer.writerow({"rxcui": rxcui, "ingredient_rxcui": ingredient_rxcui, "ingredient_name": name,
                             "term_type": term_type, "method": method, "looked_up_on": today})

    try:
        _run(new, resolve, write_ingredients, "RxCUIs", handle)
        _run(retry, lambda rxcui: ("history", _history_ingredients(api, rxcui)), write_ingredients,
             "RxCUIs retried", handle)
    finally:
        handle.close()
    print("rxnav: done", flush=True)
