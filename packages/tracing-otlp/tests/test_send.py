"""How the spans go out: the address, the headers, batches, and what happens when it fails."""

from __future__ import annotations

import base64
import json
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import pytest
from skein.sdk.settings import settings_defs
from skein.sdk.tracers import Span, SpansLost

from skein_tracing_otlp import Otlp, OtlpError

TOKEN = "otlp-token-9x7"
BASIC = base64.b64encode(b"pk-1:sk-9x7").decode()  # ends with `=`


def spans(count: int = 1) -> list[Span]:
    start, end = "2026-12-24T10:00:00+00:00", "2026-12-24T10:00:01+00:00"
    return [
        Span("a" * 32, f"{number:016x}", None, "line", "a", start, end, "ok")
        for number in range(1, count + 1)
    ]


def export(url: str, count: int = 1, **settings: Any) -> None:
    given = {"endpoint": url, "run_dir": "/runs/one", **settings}
    Otlp().export(spans(count), given)


def test_the_settings() -> None:
    defs = {item.name: item for item in settings_defs(Otlp.Config)}
    assert set(defs) == {"endpoint", "headers", "timeout", "service_name", "span_names"}
    assert defs["endpoint"].required and defs["headers"].secret and not defs["headers"].required
    assert defs["timeout"].default < 8  # the core sends the last spans for 8 s
    assert all(item.doc for item in defs.values())


@pytest.mark.parametrize(
    ("path", "asked"),
    [
        ("", "/v1/traces"),
        ("/", "/v1/traces"),
        ("/api/public/otel", "/api/public/otel/v1/traces"),
        ("/api/public/otel/", "/api/public/otel/v1/traces"),
        ("/otel/v1/traces", "/otel/v1/traces"),
    ],
)
def test_the_address(receiver: Any, path: str, asked: str) -> None:
    export(receiver.url + path)
    (got,) = receiver.got
    assert (got.method, got.path) == ("POST", asked)
    assert got.headers["content-type"] == "application/json"
    assert got.headers["user-agent"].startswith("skein-tracing-otlp/")


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "collector:4318",
        "file:///etc/passwd",
        "ftp://host/a",
        "http://",
        "http://host:port",
        f"http://user:{TOKEN}@host",
        f"http://host/a?key={TOKEN}",
        f"http://host/a#{TOKEN}",
    ],
)
def test_a_wrong_endpoint_is_refused(endpoint: str) -> None:
    with pytest.raises(ValueError, match="endpoint") as caught:
        export(endpoint)
    assert TOKEN not in str(caught.value)


def test_the_headers(receiver: Any) -> None:
    given = f"Authorization=Basic {BASIC}, x-tenant = a%2Cb ,x-empty=,"
    export(receiver.url, headers=given)
    headers = receiver.got[0].headers
    assert headers["authorization"] == f"Basic {BASIC}"
    assert (headers["x-tenant"], headers["x-empty"]) == ("a,b", "")


def test_the_type_of_the_body_is_ours(receiver: Any) -> None:
    export(receiver.url, headers="content-type=text/plain")
    assert receiver.got[0].headers["content-type"] == "application/json"


@pytest.mark.parametrize(
    "headers",
    [TOKEN, f"={TOKEN}", f"a b={TOKEN}", f"a={TOKEN}%0d%0aX-Other: 1", f"a={TOKEN}€"],
)
def test_wrong_headers_are_refused_without_their_value(receiver: Any, headers: str) -> None:
    with pytest.raises(ValueError, match="headers") as caught:
        export(receiver.url, headers=headers)
    assert TOKEN not in str(caught.value) and receiver.got == []


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_a_wrong_timeout_is_refused(receiver: Any, timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout"):
        export(receiver.url, timeout=timeout)


def test_no_span_sends_no_request(receiver: Any) -> None:
    export(receiver.url, 0)
    assert receiver.got == []


def test_a_batch_has_at_most_500_spans(receiver: Any) -> None:
    export(receiver.url, 1001)
    sizes = [len(got.body["resourceSpans"][0]["scopeSpans"][0]["spans"]) for got in receiver.got]
    assert sizes == [500, 500, 1]
    assert len({span["spanId"] for span in receiver.spans()}) == 1001


@pytest.mark.parametrize("status", [401, 403, 404, 429, 500, 502, 503])
def test_a_refusal_is_raised_once_with_its_reason(receiver: Any, answer: Any, status: int) -> None:
    body = json.dumps({"message": f"no entry for Basic {BASIC} or {BASIC}"}).encode()
    receiver.answers = [answer(status, body)]
    with pytest.raises(OtlpError) as caught:
        export(receiver.url, headers=f"Authorization=Basic {BASIC}")
    said = str(caught.value)
    assert str(status) in said and "no entry for" in said and f"{receiver.url}/v1/traces" in said
    assert BASIC not in said
    assert len(receiver.got) == 1  # the core tries again, not the tracer


@pytest.mark.parametrize("status", [400, 413, 422])
def test_a_batch_that_is_never_taken_is_lost(receiver: Any, answer: Any, status: int) -> None:
    body = json.dumps({"message": f"too large for Basic {BASIC}"}).encode()
    receiver.answers = [answer(status, body)]
    with pytest.raises(SpansLost) as caught:
        export(receiver.url, 3, headers=f"Authorization=Basic {BASIC}")
    said = caught.value.reason
    assert caught.value.count == 3
    assert str(status) in said and "too large for" in said and f"{receiver.url}/v1/traces" in said
    assert BASIC not in said
    assert len(receiver.got) == 1


def test_the_batches_after_a_lost_one_are_sent(receiver: Any, answer: Any) -> None:
    partial = b'{"partialSuccess": {"rejectedSpans": "2", "errorMessage": "too old"}}'
    receiver.answers = [answer(413, b"too large"), answer(200, partial)]
    with pytest.raises(SpansLost, match="too old") as caught:
        export(receiver.url, 1001)
    assert caught.value.count == 502
    assert len(receiver.got) == 3


def test_a_failure_after_a_lost_batch_is_a_failure(receiver: Any, answer: Any) -> None:
    """All come again then: the core knows only the whole of what it gave."""
    receiver.answers = [answer(413, b"too large"), answer(503, b"busy")]
    with pytest.raises(OtlpError, match="busy"):
        export(receiver.url, 501)


def test_a_long_answer_is_cut(receiver: Any, answer: Any) -> None:
    receiver.answers = [answer(500, b"<html>\n" + b"much " * 100_000)]
    with pytest.raises(OtlpError) as caught:
        export(receiver.url)
    assert len(str(caught.value)) < 500 and "\n" not in str(caught.value)


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_a_redirect_is_not_followed(receiver: Any, answer: Any, status: int) -> None:
    """It could take the headers to another host."""
    receiver.answers = [answer(status, b"", (("Location", f"{receiver.url}/elsewhere"),))]
    with pytest.raises(OtlpError, match=str(status)):
        export(receiver.url, headers=f"x-key={TOKEN}")
    assert [got.path for got in receiver.got] == ["/v1/traces"]


def test_no_answer_in_time(receiver: Any, answer: Any) -> None:
    receiver.answers = [answer(wait=30)]
    begin = time.monotonic()
    with pytest.raises(OtlpError, match="timed out"):
        export(receiver.url, timeout=0.2)
    assert time.monotonic() - begin < 10


def test_nobody_listens() -> None:
    with pytest.raises(OtlpError, match="http://127.0.0.1:1/v1/traces"):
        export("http://127.0.0.1:1", headers=f"x-key={TOKEN}")


@pytest.mark.parametrize("body", [b"", b"{}", b"\x0a\x00", b"[]", b'{"partialSuccess": {}}'])
def test_every_2xx_counts_as_sent(receiver: Any, answer: Any, body: bytes) -> None:
    receiver.answers = [answer(202, body)]
    export(receiver.url)


@pytest.mark.parametrize("rejected", ["1", 2])
def test_rejected_spans_are_lost_and_do_not_come_again(
    receiver: Any, answer: Any, tmp_path: Path, rejected: Any
) -> None:
    """OTLP: the client must not repeat a request that was answered with a partial success."""
    said = {"rejectedSpans": rejected, "errorMessage": f"no project for {TOKEN}"}
    receiver.answers = [answer(200, json.dumps({"partialSuccess": said}).encode())]
    with pytest.raises(SpansLost) as caught:
        export(receiver.url, 2, headers=f"x-key={TOKEN}", run_dir=str(tmp_path))
    assert caught.value.count == int(rejected)
    assert caught.value.reason == f"{receiver.url}/v1/traces rejected spans: no project for ***"
    assert len(receiver.got) == 1
    assert list(tmp_path.iterdir()) == []  # the core keeps the count and the reason


def test_rejected_spans_without_a_reason_or_a_run_folder(receiver: Any, answer: Any) -> None:
    """Any other exception would send the spans again."""
    receiver.answers = [answer(200, b'{"partialSuccess": {"rejectedSpans": "1"}}')]
    with pytest.raises(SpansLost, match="gave no reason") as caught:
        export(receiver.url, run_dir="/no/such/folder")
    assert caught.value.count == 1 and len(receiver.got) == 1


def test_no_more_spans_are_lost_than_were_sent(receiver: Any, answer: Any) -> None:
    receiver.answers = [answer(200, b'{"partialSuccess": {"rejectedSpans": 900}}')]
    with pytest.raises(SpansLost) as caught:
        export(receiver.url, 2)
    assert caught.value.count == 2


@pytest.mark.parametrize("count", [b"-1", b"0", b"Infinity", b"NaN", b"null", b'"many"'])
def test_a_count_that_is_none_is_no_loss(receiver: Any, answer: Any, count: bytes) -> None:
    receiver.answers = [answer(200, b'{"partialSuccess": {"rejectedSpans": %b}}' % count)]
    export(receiver.url)
    assert len(receiver.got) == 1


def test_a_warning_without_rejected_spans_is_no_loss(
    receiver: Any, answer: Any, tmp_path: Path
) -> None:
    receiver.answers = [answer(200, b'{"partialSuccess": {"errorMessage": "use gzip"}}')]
    export(receiver.url, run_dir=str(tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_an_error_answer_is_closed(
    receiver: Any, answer: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed: list[int] = []
    close = HTTPError.close

    def closing(error: HTTPError) -> None:
        closed.append(error.code)
        close(error)

    monkeypatch.setattr(HTTPError, "close", closing)
    receiver.answers.append(answer(400))
    with pytest.raises(SpansLost):
        export(receiver.url)
    assert closed == [400]
