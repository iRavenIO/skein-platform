"""A run store for the live test: objects in the memory of a small HTTP server that runs in a
container. The scheme is `skein-live`:

    skein-live://<name>?at=127.0.0.1:49200&at=skein-test-1a2b:49200

The engine reaches the server at the published port, a worker in a container by the name of the
server's container: the plugin takes the first address that answers.

    python -m skein_live_store <port>       # the server"""

from __future__ import annotations

import builtins
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit

from skein.sdk import StoreError

OBJECTS: dict[str, bytes] = {}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    """`/o/<key>` is an object, `/l/<prefix>` the list of the keys that start with it."""

    def _answer(self, status: int, data: bytes = b"") -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        kind, name = self.path[1], unquote(self.path[3:])
        with LOCK:
            keys, data = sorted(OBJECTS), OBJECTS.get(name)
        if kind == "l":
            self._answer(200, json.dumps([key for key in keys if key.startswith(name)]).encode())
        else:
            self._answer(404) if data is None else self._answer(200, data)

    def do_PUT(self) -> None:
        data = self.rfile.read(int(self.headers["Content-Length"]))
        name = unquote(self.path[3:])
        with LOCK:
            free = self.headers["If-None-Match"] is None or name not in OBJECTS
            if free:
                OBJECTS[name] = data
        self._answer(201 if free else 412)

    def do_DELETE(self) -> None:
        with LOCK:
            OBJECTS.pop(unquote(self.path[3:]), None)
        self._answer(204)

    def log_message(self, format: str, *args: Any) -> None:
        """Say nothing."""


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # the contract writes with many threads at the same time


class LiveRoot:
    conditional = True

    def __init__(self, addresses: builtins.list[str], prefix: str) -> None:
        self.prefix = prefix
        for address in addresses:
            self.base = f"http://{address}"
            try:
                self._ask("GET", "l", "none", seconds=5)
                return
            except StoreError:
                continue
        raise StoreError(f"no answer at {', '.join(addresses)}")

    def _ask(
        self,
        method: str,
        kind: str,
        key: str,
        data: bytes | None = None,
        headers: Mapping[str, str] | None = None,
        seconds: float = 60,
    ) -> tuple[int, bytes]:
        url = f"{self.base}/{kind}/{quote(self.prefix + key, safe='')}"
        request = urllib.request.Request(url, data, dict(headers or {}), method=method)
        try:
            with urllib.request.urlopen(request, timeout=seconds) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, b""
        except OSError as error:
            raise StoreError(f"{key}: {error}") from error

    def get(self, key: str) -> bytes:
        status, data = self._ask("GET", "o", key)
        if status == 404:
            raise KeyError(key)
        return data

    def put(self, key: str, data: bytes, *, if_absent: bool = False) -> bool:
        condition = {"If-None-Match": "*"} if if_absent else {}
        return self._ask("PUT", "o", key, data, condition)[0] == 201

    def list(self, prefix: str) -> builtins.list[str]:
        found = json.loads(self._ask("GET", "l", prefix)[1])
        return [key.removeprefix(self.prefix) for key in found]

    def delete(self, key: str) -> None:
        self._ask("DELETE", "o", key)

    def download(self, key: str, to: Path) -> None:
        Path(to).write_bytes(self.get(key))

    def upload(self, path: Path, key: str) -> None:
        self.put(key, Path(path).read_bytes())


class LiveStore:
    scheme = "skein-live"

    def open(self, url: str, settings: Mapping[str, Any]) -> LiveRoot:
        parts = urlsplit(url)
        return LiveRoot(parse_qs(parts.query)["at"], f"{parts.netloc}/")


if __name__ == "__main__":
    # In a container the server must listen on all addresses; the stand-in for Docker says less.
    host = os.environ.get("SKEIN_LIVE_HOST", "0.0.0.0")
    Server((host, int(sys.argv[1])), Handler).serve_forever()
