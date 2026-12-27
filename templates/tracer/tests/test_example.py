import json
import tempfile
from pathlib import Path

import pytest
from skein.sdk.tracers import Span, Tracer, config_of
from skein.testing import tracer_contract

from skein_tracing_example import ExampleTracer

PLACE = tempfile.TemporaryDirectory(prefix="skein-tracer-")

# What the core asks of every tracer.
TestExample = tracer_contract(
    ExampleTracer,
    settings={"path": f"{PLACE.name}/spans.jsonl"},
    broken={"path": f"{PLACE.name}/missing/spans.jsonl"},
)


def span(span_id: str = "s", parent: str | None = None, kind: str = "run") -> Span:
    start, end = "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:01+00:00"
    return Span("t", span_id, parent, kind, "Greet", start, end, "ok")


def test_each_span_is_one_line(tmp_path: Path) -> None:
    settings = {"path": str(tmp_path / "spans.jsonl")}
    tracer = ExampleTracer()
    tracer.export([span(), span("s2", "s", "line")], settings)
    tracer.export([span("s3")], settings)
    lines = (tmp_path / "spans.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["span_id"] for line in lines] == ["s", "s2", "s3"]
    assert json.loads(lines[1])["parent_span_id"] == "s"


def test_a_failed_export_raises(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        ExampleTracer().export([span()], {"path": str(tmp_path / "missing" / "spans.jsonl")})


def test_it_is_a_plugin_of_the_core() -> None:
    tracer: Tracer = ExampleTracer()  # mypy compares the methods
    assert isinstance(tracer, Tracer)
    assert config_of(tracer) is ExampleTracer.Config
