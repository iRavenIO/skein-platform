"""The tracer `otlp`: sends the spans of a run as OTLP in JSON over HTTP."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import fields
from http.client import HTTPException
from importlib.metadata import version
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from skein import Settings, setting
from skein.sdk.tracers import Span, SpansLost

from skein_tracing_otlp.encode import request

BATCH = 500  # the most spans of one request
PATH = "/v1/traces"  # what OTLP adds to the address of a receiver
ANSWER_BYTES = 64 * 1024  # the most that is read of an answer
NEVER = (400, 413, 422)  # wrong or too large: the same batch gets the same answer again
SHOWN = 300  # characters of an answer that an error shows
VERSION = version("skein-tracing-otlp")


class OtlpError(Exception):
    """The receiver did not take the spans. The text holds no header."""


class _Refused(OtlpError):
    """It will never take this batch."""


class Otlp:
    """Sends the spans of a run to an OpenTelemetry backend.

    The backend is a collector, Langfuse, or another receiver of OTLP as JSON over HTTP."""

    name = "otlp"

    class Config(Settings):
        endpoint: str = setting(
            doc="The address of the receiver, such as http://localhost:4318. /v1/traces is added "
            "when it is not there."
        )
        headers: str | None = setting(
            None,
            secret=True,
            doc="Headers for each request: name=value, with commas between them. A comma or a "
            "percent sign in a value is written as %2C or %25.",
        )
        timeout: float = setting(5.0, doc="Seconds to wait for the receiver.")
        service_name: str = setting("skein", doc="The service.name of the spans.")
        span_names: str = setting(
            "name",
            doc='The names of the spans: "name" says what ran, such as model.complete; "kind" '
            "gives skein.run, skein.line and so on.",
        )

    def export(self, spans: Sequence[Span], settings: Mapping[str, Any]) -> None:
        names = {field.name for field in fields(self.Config)}
        config = self.Config(**{name: settings[name] for name in names & settings.keys()})
        url, headers = traces_url(config.endpoint), read_headers(config.headers or "")
        if not 0 < config.timeout < float("inf"):
            raise ValueError("timeout must be a number of seconds above 0")
        if config.span_names not in ("name", "kind"):
            raise ValueError('span_names must be "name" or "kind"')
        run_id = Path(settings["run_dir"]).name
        scope = {"name": "skein-tracing-otlp", "version": VERSION}
        lost, reason = 0, ""
        for start in range(0, len(spans), BATCH):
            batch = spans[start : start + BATCH]
            body = request(batch, config.service_name, run_id, scope, config.span_names)
            # Half of a surrogate pair cannot be sent; it becomes a question mark.
            data = json.dumps(body, ensure_ascii=False).encode(errors="replace")
            try:
                rejected, why = _rejected(_post(url, data, headers, config.timeout))
            except _Refused as error:
                lost, reason = lost + len(batch), str(error)
                continue
            if rejected > 0:
                lost += min(rejected, len(batch))
                why = why or "it gave no reason"
                reason = _without(headers, f"{url} rejected spans: {why}")
        if lost:
            raise SpansLost(reason, lost)


def traces_url(endpoint: str) -> str:
    """The address for spans. An error does not show the setting, which may hold a key."""
    try:
        parts = urlsplit(endpoint)
        good = parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0
    except ValueError:
        good = False
    if not good:
        raise ValueError("endpoint must be an address such as http://localhost:4318")
    if "@" in parts.netloc or parts.query or parts.fragment:
        raise ValueError("endpoint must have no user, no query and no fragment; use headers")
    path = parts.path.rstrip("/").removesuffix(PATH)
    return f"{parts.scheme}://{parts.netloc}{path}{PATH}"


def read_headers(text: str) -> dict[str, str]:
    """`name=value,name=value`, as in `OTEL_EXPORTER_OTLP_HEADERS`. An error shows no value."""
    found: dict[str, str] = {}
    for number, item in enumerate(text.split(","), 1):
        if not item.strip():
            continue
        name, equals, value = item.partition("=")
        name, value = name.strip(), unquote(value.strip())
        if not equals or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", name):
            raise ValueError(f"headers: entry {number} is not name=value")
        if not re.fullmatch(r"[\t\x20-\x7e\xa0-\xff]*", value):
            raise ValueError(f"headers: the value of entry {number} has a character that cannot be")
        found[name] = value
    return found


class _NoRedirect(HTTPRedirectHandler):
    """A redirect could take the headers to another host. It is an error like any other answer."""

    def redirect_request(self, *_: Any) -> None:
        return None


def _post(url: str, data: bytes, headers: dict[str, str], timeout: float) -> bytes:
    ours = {"Content-Type": "application/json", "User-Agent": f"skein-tracing-otlp/{VERSION}"}
    own = {name.lower() for name in ours}
    sent = {name: value for name, value in headers.items() if name.lower() not in own}
    kind = OtlpError
    try:
        call = Request(url, data, {**sent, **ours}, method="POST")
        with build_opener(_NoRedirect).open(call, timeout=timeout) as answer:
            found: bytes = answer.read(ANSWER_BYTES)
            return found
    except HTTPError as error:
        kind = _Refused if error.code in NEVER else OtlpError
        with error:  # it holds the connection
            fault = f"{url} answered {error.code} {error.reason}: {_text(error)}"
    except (OSError, HTTPException) as error:
        reason = error.reason if isinstance(error, URLError) else error
        fault = f"{url}: {reason or type(reason).__name__}"
    raise kind(_without(headers, fault))


def _text(answer: HTTPError) -> str:
    """The start of an answer, on one line."""
    try:
        text = answer.read(ANSWER_BYTES).decode(errors="replace")
    except (OSError, HTTPException):
        return "its answer broke off"
    return " ".join(text.split())


def _without(headers: dict[str, str], text: str) -> str:
    """`text` without the values of the headers, then cut, so that no half of one stays."""
    values = {part for value in headers.values() for part in (value, value.rpartition(" ")[2])}
    for value in sorted(filter(None, values), key=len, reverse=True):
        text = text.replace(value, "***")
    return text if len(text) <= SHOWN else text[:SHOWN] + "…"


def _rejected(answer: bytes) -> tuple[int, str]:
    """How many spans of an accepted request were not taken, and why. OTLP forbids to send such a
    request again."""
    try:
        partial = json.loads(answer)["partialSuccess"]
        return int(partial["rejectedSpans"]), str(partial.get("errorMessage") or "")
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return 0, ""
