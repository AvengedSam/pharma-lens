"""NPPA ceiling prices, from the Gazette notification PDFs on nppa.gov.in.

NPPA's copyright policy allows free reproduction with the source acknowledged.
There's no consolidated price list as a file: the yearly WPI revision notification
(late March, in force from 1 April) lists every NLEM 2022 formulation, and ad hoc
notices change single prices during the year. Each notification lands separately,
with its dates, so later notices can be layered on top.

Prices are in rupees per unit (per tablet, per mL...), before GST.
"""

import re
from pathlib import Path

from .. import pdf_tables
from ..http import download, record_load
from ..land import rows_to_parquet
from ..paths import lake_dir, raw_dir

NOTIFICATIONS = [
    {
        "notification": "S.O. 1575(E)",
        "notified_on": "2026-03-25",
        "effective_from": "2026-04-01",
        "scope": "NLEM 2022 formulations, yearly WPI revision (+0.64956%)",
        "url": "https://nppa.gov.in/storage/uploads/tender/0fd8be342c35d5a46a13b281cadc5e4f.pdf",
        "rows": 767,  # "revision in ceiling prices of 767 scheduled formulations"
    },
]

# Left edges of the table's ruled cells (the same on every page of the 2026 notification)
COLUMNS = [
    ("sl_no", 0),
    ("medicine", 79),
    ("dosage_form_strength", 183),
    ("unit", 288),
    ("ceiling_price_inr", 372),
    ("earlier_so_number", 420),
    ("earlier_so_date", 480),
]
FIELDS = [name for name, _ in COLUMNS] + ["page"]
PRICE = re.compile(r"^\d+(\.\d+)?$")
DATE = re.compile(r"^\d{2}-\d{2}-\d{4}$")


def parse(pdf: Path, expected_rows: int) -> list[dict[str, str]]:
    """Rows of the price table. Raises if the table doesn't read cleanly."""
    first = pdf_tables.find_page(pdf, "(6a)")  # the English table starts after the Hindi half
    rows: list[pdf_tables.Row] = []
    for word in pdf_tables.words(pdf, first):
        column = pdf_tables.column_of(word.x0, COLUMNS)
        if column == "sl_no" and word.text.startswith("Notes"):
            break
        if column == "sl_no" and word.text == str(len(rows) + 1):
            rows.append(pdf_tables.Row(page=word.page))
            continue
        if rows:
            rows[-1].add(column, word)

    out = [
        {**{name: row.text(name) for name, _ in COLUMNS[1:]}, "sl_no": str(n), "page": str(row.page)}
        for n, row in enumerate(rows, start=1)
    ]
    problems = [
        r["sl_no"] for r in out
        if not PRICE.match(r["ceiling_price_inr"]) or not DATE.match(r["earlier_so_date"])
        or not r["unit"] or not r["medicine"] or not r["dosage_form_strength"]
    ]
    if len(out) != expected_rows or problems:
        raise ValueError(f"{pdf.name}: read {len(out)} rows, expected {expected_rows}; "
                         f"rows that didn't read cleanly: {problems[:20]}")
    return out


def ingest() -> None:
    for notice in NOTIFICATIONS:
        number = re.search(r"\d+", notice["notification"]).group()
        key = f"so_{number}_{notice['notified_on']}"  # so_1575_2026-03-25
        pdf = raw_dir("nppa") / f"{key}.pdf"
        info = download(notice["url"], pdf)
        rows = parse(pdf, notice["rows"])
        dest = lake_dir("nppa") / "ceiling_prices" / f"notification={key}" / "part.parquet"
        constants = {k: notice[k] for k in ("notification", "notified_on", "effective_from", "scope")}
        count = rows_to_parquet(rows, FIELDS, dest, source_file=pdf.name, constants=constants)
        record_load("nppa_ceiling_prices", period=notice["effective_from"], url=notice["url"],
                    file=pdf.name, bytes=info["bytes"], sha256=info["sha256"], rows=count)
        print(f"nppa {notice['notification']}: {count:,} formulations")
