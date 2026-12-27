"""The tracer with a real receiver (docs/tracing-otlp.md · Try it with your backend). Runs only when
`SKEIN_OTLP_TEST_ENDPOINT` is set."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from skein.sdk.tracers import Span
from skein.testing import tracer_contract

from skein_tracing_otlp import Otlp

ENDPOINT = os.environ.get("SKEIN_OTLP_TEST_ENDPOINT", "")
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not ENDPOINT, reason="SKEIN_OTLP_TEST_ENDPOINT is not set"),
]
SETTINGS: dict[str, Any] = {
    "endpoint": ENDPOINT,
    "headers": os.environ.get("SKEIN_OTLP_TEST_HEADERS") or None,
    "service_name": "skein-live-test",
}

TestLive = tracer_contract(Otlp, settings=SETTINGS, broken={"endpoint": "http://127.0.0.1:1"})


def test_a_trace_to_look_at(capsys: pytest.CaptureFixture[str]) -> None:
    """A run with a call of a model, now, with ids of its own. Its trace id is printed: open it in
    the backend."""
    trace, begin = uuid4().hex, datetime.now(UTC) - timedelta(seconds=10)
    names = [("run", "live"), ("branch", "main"), ("line", "ask"), ("attempt", "run 1")]
    names += [("call", "model.complete"), ("retry", "try 2")]
    call = {
        "skein.contract": "skein_drivers_model.contract:Model",
        "skein.driver": "skein_drivers_model.openai:OpenAIModel",
        "skein.settings": {"model": "live-test"},
        "skein.input_tokens": 5,
        "skein.output_tokens": 2,
        "skein.request": {"prompt": "Say hello."},
        "skein.answer": {"text": "Hello."},
    }
    ids = [uuid4().hex[:16] for _ in names]
    spans = [
        Span(
            trace,
            ids[depth],
            ids[depth - 1] if depth else None,
            kind,
            name,
            (begin + timedelta(seconds=depth / 2)).isoformat(),
            (begin + timedelta(seconds=9 - depth)).isoformat(),
            "ok",
            call if kind == "call" else {},
        )
        for depth, (kind, name) in enumerate(names)
    ]
    Otlp().export(spans[::-1], {**SETTINGS, "run_dir": "/runs/skein-live-test"})
    with capsys.disabled():
        print(f"\ntrace {trace}")
