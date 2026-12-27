"""A receiver of OTLP on 127.0.0.1, and a check of what it gets against the OTLP schema."""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Collection, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, NamedTuple

import pytest


class Answer(NamedTuple):
    status: int = 200
    body: bytes = b"{}"
    headers: tuple[tuple[str, str], ...] = ()
    wait: float = 0.0  # seconds before the answer


class Got(NamedTuple):
    method: str
    path: str
    headers: dict[str, str]  # names in lower case
    body: Any


class Receiver:
    """Keeps every request. It gives the answers of `answers` in turn, then 200."""

    def __init__(self) -> None:
        self.got: list[Got] = []
        self.answers: list[Answer] = []
        self.closing = threading.Event()
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def _take(self) -> None:
                data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                names = {name.lower(): value for name, value in self.headers.items()}
                body = json.loads(data) if data else None
                receiver.got.append(Got(self.command, self.path, names, body))
                answer = receiver.answers.pop(0) if receiver.answers else Answer()
                if answer.wait and receiver.closing.wait(answer.wait):
                    return
                self.send_response(answer.status)
                for name, value in answer.headers:
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(answer.body)))
                self.end_headers()
                self.wfile.write(answer.body)

            do_POST = do_GET = _take

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()

    def close(self) -> None:
        self.closing.set()
        self.server.shutdown()
        self.server.server_close()

    def spans(self) -> list[dict[str, Any]]:
        """All spans that came, each request checked against the schema."""
        for request in self.got:
            check_request(request.body)
        return [
            span
            for request in self.got
            for resource in request.body["resourceSpans"]
            for scope in resource["scopeSpans"]
            for span in scope["spans"]
        ]


@pytest.fixture
def receiver() -> Iterator[Receiver]:
    made = Receiver()
    yield made
    made.close()


@pytest.fixture
def answer() -> type[Answer]:
    return Answer


@pytest.fixture
def values() -> Any:
    """The attributes of a span, an event or a resource as a dict of plain values."""
    return plain


def plain(holder: dict[str, Any]) -> dict[str, Any]:
    return {item["key"]: _plain(item["value"]) for item in holder.get("attributes", [])}


def _plain(value: dict[str, Any]) -> Any:
    ((kind, given),) = value.items()
    if kind == "arrayValue":
        return [_plain(item) for item in given["values"]]
    return int(given) if kind == "intValue" else given


# The JSON form of `ExportTraceServiceRequest` (opentelemetry-proto, `trace/v1/trace.proto`): names
# in lowerCamelCase, ids as hexadecimal text, enums as numbers, 64-bit integers as text.


def _fields(value: Any, needed: set[str], optional: Collection[str] = ()) -> None:
    assert isinstance(value, dict), value
    assert needed <= value.keys() <= needed | set(optional), sorted(value)


def check_request(body: Any) -> None:
    _fields(body, {"resourceSpans"})
    for resource in body["resourceSpans"]:
        _fields(resource, {"resource", "scopeSpans"})
        _fields(resource["resource"], {"attributes"})
        _check_attributes(resource["resource"]["attributes"])
        for scope in resource["scopeSpans"]:
            _fields(scope, {"scope", "spans"})
            _fields(scope["scope"], {"name", "version"})
            for span in scope["spans"]:
                _check_span(span)


def _check_span(span: Any) -> None:
    needed = {"traceId", "spanId", "name", "kind", "startTimeUnixNano", "endTimeUnixNano", "status"}
    _fields(span, needed, {"parentSpanId", "attributes", "events"})
    assert re.fullmatch("[0-9a-f]{32}", span["traceId"]) and int(span["traceId"], 16)
    for name in {"spanId", "parentSpanId"} & span.keys():
        assert re.fullmatch("[0-9a-f]{16}", span[name]) and int(span[name], 16)
    assert isinstance(span["name"], str) and span["name"]
    assert type(span["kind"]) is int and 1 <= span["kind"] <= 5
    assert _nanos(span["startTimeUnixNano"]) <= _nanos(span["endTimeUnixNano"])
    _fields(span["status"], {"code"}, {"message"})
    assert span["status"]["code"] in (0, 1, 2)
    assert isinstance(span["status"].get("message", ""), str)
    _check_attributes(span.get("attributes", []))
    for event in span.get("events", []):
        _fields(event, {"timeUnixNano", "name"}, {"attributes"})
        _nanos(event["timeUnixNano"])
        assert isinstance(event["name"], str) and event["name"]
        _check_attributes(event.get("attributes", []))


def _nanos(value: Any) -> int:
    assert isinstance(value, str) and re.fullmatch("[0-9]+", value), value
    assert int(value) < 2**64
    return int(value)


def _check_attributes(items: Any) -> None:
    assert isinstance(items, list)
    for item in items:
        _fields(item, {"key", "value"})
        assert isinstance(item["key"], str) and item["key"]
        _check_value(item["value"])
    keys = [item["key"] for item in items]
    assert len(keys) == len(set(keys)), "a key is there twice"


def _check_value(value: Any) -> None:
    assert isinstance(value, dict) and len(value) == 1, value
    ((kind, given),) = value.items()
    if kind == "arrayValue":
        _fields(given, {"values"})
        for item in given["values"]:
            _check_value(item)
        assert len({next(iter(item)) for item in given["values"]}) <= 1, "types are mixed"
    elif kind == "intValue":
        assert isinstance(given, str) and -(2**63) <= int(given) < 2**63
    elif kind == "doubleValue":
        assert type(given) in (int, float) or given in ("NaN", "Infinity", "-Infinity")
    else:
        assert {"stringValue": str, "boolValue": bool}[kind] is type(given)
