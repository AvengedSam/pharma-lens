"""Where data lives. Set PHARMA_LENS_DATA to keep data outside the repo."""

import os
from pathlib import Path


def data_dir() -> Path:
    root = os.environ.get("PHARMA_LENS_DATA")
    path = Path(root) if root else Path.cwd() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def raw_dir(source: str) -> Path:
    """Downloads as they arrive. Untrusted, never executed."""
    path = data_dir() / "raw" / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def lake_dir(source: str) -> Path:
    """Faithful Parquet copies of each source, all columns as text."""
    path = data_dir() / "lake" / source
    path.mkdir(parents=True, exist_ok=True)
    return path


def warehouse_path() -> Path:
    return data_dir() / "pharma_lens.duckdb"
