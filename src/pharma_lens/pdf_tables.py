"""Read ruled tables out of text PDFs (Indian Gazette notifications).

Two common methods get these tables wrong. Layout text and pdfplumber's table finder
both group words by position on the page, and in these files cells are centred
vertically, so a price can land on the next drug's row. The PDF's own content order
(what `pdftotext -raw` shows) keeps each row together but loses the columns.

This reader uses both: words come in content order, so a new row starts only when its
first cell appears, and each word's x position says which column it belongs to.
"""

from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber


@dataclass
class Word:
    text: str
    x0: float
    top: float
    page: int


@dataclass
class Row:
    """One table row: the text of each column, kept line by line.
    A line's position is (page, top), so a row split by a page break stays in order."""
    page: int
    cells: dict[str, list[tuple[tuple[int, float], str]]] = field(default_factory=dict)

    def add(self, column: str, word: Word) -> None:
        lines = self.cells.setdefault(column, [])
        # words on the same line (same page, within 2 points) join with a space
        for i, ((page, top), text) in enumerate(lines):
            if page == word.page and abs(top - word.top) < 2:
                lines[i] = ((page, top), text + " " + word.text)
                return
        lines.append(((word.page, word.top), word.text))

    def text(self, column: str, sep: str = " ") -> str:
        return sep.join(text for _, text in self.lines(column))

    def lines(self, column: str) -> list[tuple[tuple[int, float], str]]:
        return sorted(self.cells.get(column, []))


def find_page(pdf_path: Path, marker: str, start: int = 0) -> int:
    """1-based number of the first page at or after start whose text contains marker."""
    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages[start:], start=start + 1):
            if marker in (page.extract_text() or ""):
                return number
    raise ValueError(f"{marker!r} not found in {pdf_path.name}")


def words(pdf_path: Path, first_page: int, last_page: int | None = None, header_bottom: float = 50) -> list[Word]:
    """Words in content order, skipping the running page header (above header_bottom)."""
    out = []
    with pdfplumber.open(pdf_path) as pdf:
        pages = pdf.pages[first_page - 1:last_page]
        for number, page in enumerate(pages, start=first_page):
            for w in page.extract_words(use_text_flow=True, keep_blank_chars=False):
                if w["top"] >= header_bottom:
                    out.append(Word(w["text"], w["x0"], w["top"], number))
    return out


def column_of(x0: float, columns: list[tuple[str, float]]) -> str:
    """columns: (name, left edge) in left-to-right order. Returns the column x0 falls in."""
    name = columns[0][0]
    for column, left in columns:
        if x0 >= left:
            name = column
    return name
