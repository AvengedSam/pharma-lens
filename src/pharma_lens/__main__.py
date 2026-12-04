"""Command line: python -m pharma_lens ingest <source> [options]."""

import argparse
import re
import sys

from .http import SourceBlocked
from .sources import faers, iip, janaushadhi_sales, medicaid, nlem, nppa, partd, rxnav_names, rxnorm, rxnorm_history


def _years(text: str) -> list[int]:
    start, _, end = text.partition("-")
    return list(range(int(start), int(end or start) + 1))


def _quarter(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d{4})[qQ]([1-4])", text)
    if not match:
        raise argparse.ArgumentTypeError("use the form 2021q1")
    return int(match.group(1)), int(match.group(2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pharma_lens")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="download a source and land it as Parquet")
    sources = ingest.add_subparsers(dest="source", required=True)

    m = sources.add_parser("medicaid")
    m.add_argument("--years", type=_years, default=_years("2021-2026"))
    f = sources.add_parser("faers")
    f.add_argument("--from", dest="start", type=_quarter, default=(2021, 1))
    f.add_argument("--to", dest="end", type=_quarter, default=None)
    sources.add_parser("rxnorm")
    sources.add_parser("rxnav-history", help="look up NDCs the current RxNorm release lacks (cached)")
    sources.add_parser("nlem", help="India's essential medicines list (PDF)")
    sources.add_parser("nppa", help="India's ceiling prices (Gazette PDFs)")
    sources.add_parser("janaushadhi-sales", help="Jan Aushadhi sales by state and year (PIB)")
    sources.add_parser("iip", help="pharma production index, monthly (MoSPI API)")
    sources.add_parser("rxnav-names", help="look up NLEM and NPPA medicine names in RxNorm (cached)")
    p = sources.add_parser("partd")
    p.add_argument("--list-only", action="store_true", help="show the files that would be downloaded")
    for sub in (m, f, sources.choices["rxnorm"], p):
        sub.add_argument("--keep-raw", action="store_true", help="keep the downloaded file after landing")
    for sub in (m, f):
        sub.add_argument("--force", action="store_true", help="reload periods that are already landed")

    args = parser.parse_args(argv)
    try:
        if args.source == "medicaid":
            medicaid.ingest(args.years, args.keep_raw, args.force)
        elif args.source == "faers":
            faers.ingest(args.start, args.end, args.keep_raw, args.force)
        elif args.source == "rxnorm":
            rxnorm.ingest(args.keep_raw)
        elif args.source == "rxnav-history":
            rxnorm_history.ingest()
        elif args.source == "nlem":
            nlem.ingest()
        elif args.source == "nppa":
            nppa.ingest()
        elif args.source == "janaushadhi-sales":
            janaushadhi_sales.ingest()
        elif args.source == "iip":
            iip.ingest()
        elif args.source == "rxnav-names":
            rxnav_names.ingest()
        elif args.source == "partd":
            if args.list_only:
                for key, files in partd.discover().items():
                    for period, url in files.items():
                        print(f"{key}\t{period}\t{url}")
            else:
                partd.ingest(args.keep_raw)
    except SourceBlocked as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
