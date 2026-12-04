"""Land delimited text files as Parquet. Every column stays text: typing happens in dbt."""

import csv
from pathlib import Path

import duckdb


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def text_to_parquet(
    src: Path,
    dest: Path,
    *,
    delim: str = ",",
    header: bool = True,
    names: list[str] | None = None,
    keep: list[str] | None = None,
    quote: str = '"',
    constants: dict[str, str] | None = None,
    encoding: str = "utf-8",
    source_file: str | None = None,
) -> int:
    """Copy a delimited file to Parquet and return its row count.

    names: column names for files without a header row.
    keep: only these columns (names are lower-cased first); a column the file
          lacks comes through as null, so every period has the same shape.
    constants: extra text columns added to every row, such as the year or quarter.
    source_file: the name kept in _source_file (defaults to src's name).
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    options = [
        f"delim={_literal(delim)}",
        f"header={'true' if header else 'false'}",
        "all_varchar=true",
        "normalize_names=true",
        f"quote={_literal(quote)}",
        f"escape={_literal(quote)}",
        "null_padding=true",
        "strict_mode=false",
        f"encoding={_literal(encoding)}",
    ]
    if names:
        options.append("names=[" + ", ".join(_literal(n) for n in names) + "]")
    source = f"read_csv({_literal(str(src))}, {', '.join(options)})"
    con = duckdb.connect()
    if keep:
        present = {row[0].lower() for row in con.execute(f"describe select * from {source}").fetchall()}
        columns = ", ".join(f'"{c}"' if c in present else f"null::varchar as {c}" for c in keep)
    else:
        columns = "*"
    extras = "".join(f", {_literal(v)} as {k}" for k, v in (constants or {}).items())
    extras += f", {_literal(source_file or src.name)} as _source_file"
    try:
        con.execute(
            f"copy (select {columns}{extras} from {source}) "
            f"to {_literal(str(dest))} (format parquet, compression zstd)"
        )
        return con.execute(f"select count(*) from read_parquet({_literal(str(dest))})").fetchone()[0]
    finally:
        con.close()


def rows_to_parquet(
    rows: list[dict[str, str]],
    fields: list[str],
    dest: Path,
    *,
    source_file: str,
    constants: dict[str, str] | None = None,
) -> int:
    """Land rows read out of a PDF or web page, through the same path as delimited files."""
    staging = dest.with_name(dest.stem + ".rows.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with staging.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in fields} for row in rows)
    try:
        return text_to_parquet(staging, dest, constants=constants, source_file=source_file)
    finally:
        staging.unlink(missing_ok=True)
