"""Jan Aushadhi sales by state and financial year, from a PIB release of a Lok Sabha answer.

PIB allows free reproduction with the source acknowledged. These are yearly sales at MRP
across all Jan Aushadhi Kendras in a state, in crore rupees. There is no drug-level or
district-level figure anywhere free: label them as Jan Aushadhi sales, never as India's
drug sales.
"""

import html
import re
from html.parser import HTMLParser

from ..http import fetch_text, record_load
from ..land import rows_to_parquet
from ..paths import lake_dir, raw_dir

RELEASES = [
    {
        "release": "PIB 2203000",
        "released_on": "2025-12-12",
        "title": "Lok Sabha written reply, Annexure II: state-wise sales at MRP",
        "url": "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2203000",
        "stated_total_crore": 6290.23,
    },
]
FIELDS = ["state", "financial_year", "sales_crore_inr", "is_total_row"]


class _Tables(HTMLParser):
    """Every <table> as a list of rows of cell text."""

    def __init__(self):
        super().__init__()
        self.tables, self._table, self._row, self._cell = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = ""

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join(html.unescape(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell += data


def parse(page: str, stated_total: float) -> list[dict[str, str]]:
    parser = _Tables()
    parser.feed(page)
    # the release also has a state table of Kendra counts; the sales one has FY columns
    table = next(t for t in parser.tables
                 if t and "State / Union territory" in t[0] and any(h.startswith("FY ") for h in t[0]))
    header = table[0]
    years = [(i, h) for i, h in enumerate(header) if re.match(r"FY \d{4}-\d{2}$", h)]
    rows = []
    for cells in table[1:]:
        if len(cells) < len(header):
            continue
        state = cells[1] or cells[0]
        is_total = state.lower().startswith("total")
        for i, year in years:
            rows.append({"state": state, "financial_year": year.removeprefix("FY "),
                         "sales_crore_inr": cells[i].replace(",", ""), "is_total_row": str(is_total).lower()})
    states = sum(float(r["sales_crore_inr"]) for r in rows if r["is_total_row"] == "false")
    if abs(states - stated_total) > 0.5:
        raise ValueError(f"state sales add up to {states:,.2f} crore, the release says {stated_total:,.2f}")
    return rows


def ingest() -> None:
    for release in RELEASES:
        key = release["release"].replace(" ", "_").lower()
        page = fetch_text(release["url"])
        (raw_dir("janaushadhi_sales") / f"{key}.html").write_text(page, encoding="utf-8")
        rows = parse(page, release["stated_total_crore"])
        dest = lake_dir("janaushadhi_sales") / f"release={key}" / "part.parquet"
        constants = {"release": release["release"], "released_on": release["released_on"], "url": release["url"]}
        count = rows_to_parquet(rows, FIELDS, dest, source_file=f"{key}.html", constants=constants)
        record_load("janaushadhi_sales", period=release["released_on"], url=release["url"],
                    file=f"{key}.html", bytes=len(page.encode("utf-8")), rows=count)
        print(f"janaushadhi sales {release['release']}: {count:,} state-year rows")
