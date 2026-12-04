"""Serve the live page on this machine: site/ is the root and /data/ comes straight from serving/.

DuckDB-WASM reads a Parquet file with HTTP range requests, fetching only the footer and the row
groups a query needs. Python's built-in server ignores the Range header, so this one adds it.

    python site/dev_server.py [port]
"""
import http.server
import os
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent
DATA = SITE.parent / "serving"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/data/"):
            return str(DATA / Path(clean[len("/data/"):]).name)
        return super().translate_path(path)

    def log_request(self, code="-", size="-") -> None:
        requested = self.headers.get("Range") if self.headers else None
        suffix = f" range={requested}" if requested else ""
        self.log_message('"%s" %s %s%s', self.requestline, str(code), str(size), suffix)

    def end_headers(self) -> None:
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_head(self):
        self._remaining = None
        requested = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not requested or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested.strip())
        if not match or match.groups() == ("", ""):
            self.send_error(416, "Unsupported range")
            return None
        first, last = match.groups()
        if first == "":
            start, end = max(0, size - int(last)), size - 1
        else:
            start, end = int(first), min(int(last) if last else size - 1, size - 1)
        if start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        source = open(path, "rb")
        source.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return source

    def copyfile(self, source, outputfile) -> None:
        remaining = getattr(self, "_remaining", None)
        if remaining is None:
            super().copyfile(source, outputfile)
            return
        while remaining > 0:
            chunk = source.read(min(65536, remaining))
            if not chunk:
                break
            outputfile.write(chunk)
            remaining -= len(chunk)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Pharma Lens on http://127.0.0.1:{port}/")
    server.serve_forever()
