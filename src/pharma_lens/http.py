"""Small HTTP helpers: polite requests, streamed downloads with a hash, load records."""

import hashlib
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .paths import data_dir

USER_AGENT = "pharma-lens-pipeline/0.1"
CHUNK = 1024 * 1024


class SourceBlocked(RuntimeError):
    """The server refused us (for example data.cms.gov from some networks)."""


def _open(url: str, timeout: int):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        return urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise SourceBlocked(f"{url} refused the request (HTTP {error.code}).") from error
        raise


def fetch_text(url: str, timeout: int = 60) -> str:
    with _open(url, timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_json(url: str, timeout: int = 60):
    return json.loads(fetch_text(url, timeout))


def download(url: str, dest: Path, retries: int = 3, timeout: int = 120) -> dict:
    """Stream url to dest and return its size and SHA-256. Reuses an existing file."""
    if dest.exists():
        return {"bytes": dest.stat().st_size, "sha256": sha256_of(dest), "reused": True}
    partial = dest.with_name(dest.name + ".part")
    for attempt in range(1, retries + 1):
        try:
            digest = hashlib.sha256()
            size = 0
            with _open(url, timeout) as response, partial.open("wb") as out:
                while chunk := response.read(CHUNK):
                    out.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
            partial.replace(dest)
            return {"bytes": size, "sha256": digest.hexdigest(), "reused": False}
        except SourceBlocked:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            partial.unlink(missing_ok=True)
            if attempt == retries:
                raise RuntimeError(f"Download failed after {retries} tries: {url}: {error}") from error
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def record_load(source: str, **fields) -> None:
    """Append one line per landed file, so every number traces back to a source file."""
    log = data_dir() / "lake" / "_loads" / "loads.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    entry = {"source": source, "loaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields}
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
