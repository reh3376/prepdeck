#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Serve this prep book on this computer and save notes into ./notes.

Run from this folder:
    uv run serve.py          (or: python3 serve.py)

The book opens in your browser. Every note you write in the notepad is saved
as a Markdown file in ./notes, with no folder prompt. Only this computer can
reach the server (it listens on 127.0.0.1). Stop it with Ctrl+C.

Standard library only; Python 3.9 or newer (the version macOS ships).
"""

from __future__ import annotations

import argparse
import json
import re
import socketserver
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
NOTES = ROOT / "notes"
NOTE_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}_n-[a-z0-9-]{1,40}\.md$", re.IGNORECASE)
MAX_NOTE_BYTES = 1_000_000
LOCAL_HOSTS = {"127.0.0.1", "localhost"}


class BookHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format: str, *args) -> None:  # keep the terminal quiet
        return

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _local_only(self) -> bool:
        """Refuse requests whose Host is not this machine (guards against DNS rebinding)."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        if host in LOCAL_HOSTS:
            return True
        self._json(403, {"error": "local requests only"})
        return False

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _note_name(self) -> str | None:
        name = unquote(urlsplit(self.path).path[len("/api/notes/") :])
        return name if NOTE_NAME.match(name) else None

    def list_directory(self, path):  # no directory listings (they would list every note)
        self.send_error(404, "Not found")

    def do_GET(self) -> None:
        if not self._local_only():
            return
        if urlsplit(self.path).path == "/api/notes":
            NOTES.mkdir(exist_ok=True)
            notes = [
                {"name": p.name, "text": p.read_text(encoding="utf-8")}
                for p in sorted(NOTES.glob("*.md"))
                if NOTE_NAME.match(p.name)
            ]
            self._json(200, {"notes": notes})
            return
        super().do_GET()

    def do_HEAD(self) -> None:
        if self._local_only():
            super().do_HEAD()

    def do_PUT(self) -> None:
        if not self._local_only():
            return
        if not urlsplit(self.path).path.startswith("/api/notes/"):
            self._json(404, {"error": "not found"})
            return
        name = self._note_name()
        if name is None:
            self._json(400, {"error": "bad note name"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_NOTE_BYTES:
            self._json(413, {"error": "note is empty or too large"})
            return
        data = self.rfile.read(length)
        NOTES.mkdir(exist_ok=True)
        tmp = NOTES / f".{name}.tmp"
        tmp.write_bytes(data)
        tmp.replace(NOTES / name)  # atomic on the same file system
        self._json(200, {"saved": name})

    def do_DELETE(self) -> None:
        if not self._local_only():
            return
        if not urlsplit(self.path).path.startswith("/api/notes/"):
            self._json(404, {"error": "not found"})
            return
        name = self._note_name()
        if name is None:
            self._json(400, {"error": "bad note name"})
            return
        target = NOTES / name
        if not target.exists():
            self._json(404, {"error": "no such note"})
            return
        target.unlink()
        self._json(200, {"deleted": name})


class BookServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        # HTTPServer looks up the address's host name here (socket.getfqdn), which can stall
        # for many seconds on a Mac. The name is never used, so skip the lookup.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def bind(preferred: int) -> BookServer:
    """Bind the preferred port directly (address reuse is on, so a restart gets it back at once);
    if another program holds it, let the system pick a free port."""
    try:
        return BookServer(("127.0.0.1", preferred), BookHandler)
    except OSError:
        return BookServer(("127.0.0.1", 0), BookHandler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the prep book and save notes into ./notes")
    parser.add_argument("--port", type=int, default=4611, help="port to try first (default 4611)")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args()

    NOTES.mkdir(exist_ok=True)
    server = bind(args.port)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/index.html"
    print(f"Prep book: {url}")
    print(f"Notes are saved in: {NOTES}")
    print("Stop with Ctrl+C.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
