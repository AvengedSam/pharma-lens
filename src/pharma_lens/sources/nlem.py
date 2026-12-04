"""National List of Essential Medicines 2022, from the Gazette copy on nppa.gov.in
(S.O. 5249(E), 11 Nov 2022, Schedule I of the Drugs (Prices Control) Order).

NPPA's copyright policy allows free reproduction with the source acknowledged.
The PDF is Hindi first, then English; only the English half is read.

One row per medicine and dosage form/strength. A medicine listed in two sections
(marked * in the PDF, with a footnote) appears under both section numbers.
"""

import re
from pathlib import Path

from .. import pdf_tables
from ..http import download, record_load
from ..land import rows_to_parquet
from ..paths import lake_dir, raw_dir

URL = "https://nppa.gov.in/storage/uploads/pdf/nlem-2022pdf-0cd1d2b28855bf30128875ab19fc5304.pdf"
EDITION = "NLEM 2022"
NOTIFICATION = "S.O. 5249(E)"
NOTIFIED_ON = "2022-11-11"
# Numbered medicine entries (a medicine listed in two sections counts twice). Checked on
# 4 Dec 2026 against an independent read of the PDF text; 385 distinct names against the
# 384 medicines NLEM 2022 states.
EXPECTED_ENTRIES = 459

# Left edges of the ruled cells in the English half
COLUMNS = [("section_no", 0), ("medicine", 119), ("level", 250), ("dosage", 334)]
FIELDS = ["section_no", "medicine", "level_of_care", "formulation_no", "dosage_form_strength",
          "section_name", "subsection_name", "page"]

# 1.1.3, 5.2.1.1, or a heading's "1.1-" (sometimes glued to its first word: "1.2-Local")
NUMBER = re.compile(r"^(\d+(?:\.\d+)+)(?:-(.*))?$")
LEVEL = re.compile(r"^[PST](,[PST])*$")
LEVEL_WORD = re.compile(r"^[PST](,[PST])*,?$")  # "P,S,T", or "S," and "T" as two words


def _dosage_entries(lines: list) -> list[tuple]:
    """(position, text) per formulation. Stacked strengths are one per line; a line that starts
    in lower case, a digit or a bracket continues the previous one
    ("Injection 1% (A) + 1:200000" / "(5 mcg/mL) (B)")."""
    entries: list[list] = []
    for position, text in lines:
        if entries and not text[:1].isupper():
            entries[-1][1] += " " + text
        else:
            entries.append([position, text])
    return [tuple(e) for e in entries]


def _level_for(position, levels: list) -> str:
    """The level printed on the formulation's own line, else the nearest one above it, else
    the first. Most medicines have one level for every strength; a few differ by strength
    (Glyceryl trinitrate: tablet P,S,T, injection S,T)."""
    distinct = {text for _, text in levels}
    if len(distinct) == 1:
        return distinct.pop()
    same_line = [text for (page, top), text in levels if page == position[0] and abs(top - position[1]) < 2]
    if same_line:
        return same_line[0]
    above = [text for p, text in levels if p <= position]
    return above[-1] if above else levels[0][1]


def parse(pdf: Path) -> list[dict[str, str]]:
    first = pdf_tables.find_page(pdf, "SCHEDULE-I", start=40)  # the English half
    records: list[dict] = []          # medicines and headings, in order
    current: dict | None = None       # the record words are being added to
    awaiting_section = False          # just saw the word "Section"

    def start(kind: str, number: str, page: int) -> dict:
        # a row split by a page break shows its name before its number: pick that part up
        row = current["row"] if current is not None and current["kind"] == "unnumbered" else pdf_tables.Row(page)
        record = {"kind": kind, "number": number, "row": row}
        records.append(record)
        return record

    for word in pdf_tables.words(pdf, first):
        column = pdf_tables.column_of(word.x0, COLUMNS)
        if column == "section_no" and word.text == "Explanation.":
            break
        if awaiting_section:
            awaiting_section = False
            if word.text.isdigit():
                # "Section 1", centred above the table. Footnotes say "Section 4.2.1": not a match.
                current = start("section", word.text, word.page)
                continue
        if word.text == "Section":
            awaiting_section = True
            continue
        if column == "section_no":
            match = NUMBER.match(word.text)
            if match:
                current = start("entry", match.group(1), word.page)
                if match.group(2):
                    current["row"].add("all", pdf_tables.Word(match.group(2), word.x0, word.top, word.page))
            elif current is not None and (current["kind"] == "section" or not current["row"].cells.get("level")):
                # a heading's words run into this column ("1.2-Local Anaesthetics", wrapped lines)
                current["row"].add("all", word)
            else:
                current = None  # after a medicine: a footnote ("*Oxygen is also listed in...")
            continue
        if column == "medicine" and word.text == "Medicine":
            current = None  # the repeated table header
            continue
        if column == "level" and not LEVEL_WORD.match(word.text) and current is not None and current["kind"] == "entry":
            # the dosage column starts further left on some pages ("Tablet" at x=328 on page 77)
            column = "dosage"
        if (column == "medicine" and current is not None and current["kind"] == "entry"
                and current["row"].cells.get("level") and current["row"].cells.get("dosage")):
            # a medicine name after this row's strengths starts the next row, whose number
            # is printed on the following page (Piperacillin + Tazobactam, 6.2.1.13)
            current = {"kind": "unnumbered", "number": "", "row": pdf_tables.Row(word.page)}
        if current is not None:
            current["row"].add(column, word)
            current["row"].add("all", word)  # headings run across the page: keep every word

    sections: dict[str, str] = {}
    headings: dict[str, str] = {}
    rows: list[dict[str, str]] = []
    for record in records:
        row = record["row"]
        levels = [(position, text.replace(" ", "")) for position, text in row.lines("level")]
        levels = [(position, text) for position, text in levels if LEVEL.match(text)]
        if record["kind"] == "section":
            sections[record["number"]] = row.text("all")
            continue
        if not levels:
            # a sub-section heading such as "1.1- General Anaesthetics and Oxygen"
            headings[record["number"]] = row.text("all").strip(" -")
            continue
        number = record["number"]
        parts = number.split(".")
        # the heading path below the section: "5.2" then "5.2.1" for medicine 5.2.1.1
        path = [headings[p] for p in (".".join(parts[:i]) for i in range(2, len(parts))) if headings.get(p)]
        entries = _dosage_entries(row.lines("dosage")) or [(levels[0][0], "")]
        for n, (position, entry) in enumerate(entries, start=1):
            rows.append({
                "section_no": number,
                "medicine": row.text("medicine"),
                "level_of_care": _level_for(position, levels),
                "formulation_no": str(n),
                "dosage_form_strength": entry,
                "section_name": sections.get(parts[0], ""),
                "subsection_name": " > ".join(path),
                "page": str(row.page),
            })
    return rows


def ingest() -> None:
    pdf = raw_dir("nlem") / "nlem_2022_so_5249e.pdf"
    info = download(URL, pdf)
    rows = parse(pdf)
    medicines = {r["section_no"] for r in rows}
    if len(medicines) != EXPECTED_ENTRIES or any(not r["medicine"] for r in rows):
        raise ValueError(f"NLEM read {len(medicines)} numbered medicine entries, expected {EXPECTED_ENTRIES}")
    dest = lake_dir("nlem") / "nlem_2022" / "part.parquet"
    count = rows_to_parquet(rows, FIELDS, dest, source_file=pdf.name,
                            constants={"edition": EDITION, "notification": NOTIFICATION, "notified_on": NOTIFIED_ON})
    record_load("nlem", period=NOTIFIED_ON, url=URL, file=pdf.name, bytes=info["bytes"],
                sha256=info["sha256"], rows=count)
    print(f"nlem: {len(medicines):,} medicine entries, {count:,} formulations")
