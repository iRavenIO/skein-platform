"""Spans of Skein as a request of OTLP in JSON (docs/tracing-otlp.md · What is sent)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from skein.sdk.tracers import Span

INTERNAL, CLIENT = 1, 3  # `SpanKind`
OK, ERROR = 1, 2  # `StatusCode`
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
PROMPT = ("gen_ai.content.prompt", "gen_ai.prompt")  # the name of the event, and its attribute
COMPLETION = ("gen_ai.content.completion", "gen_ai.completion")
OPERATIONS = {"complete": "chat", "structured": "chat", "embed": "embeddings"}  # of `Model`
MOST_NAME = 200  # characters of a name; Saga of Odin refuses a span with a longer one


def request(
    spans: Sequence[Span],
    service_name: str,
    run_id: str,
    scope: dict[str, str],
    span_names: str = "name",
) -> dict[str, Any]:
    """The body of one `ExportTraceServiceRequest`: one resource, that of the run."""
    resource = {"service.name": service_name, "skein.run_id": run_id}
    made = [_span(span, run_id, span_names) for span in spans]
    found = [{"scope": scope, "spans": made}]
    return {
        "resourceSpans": [{"resource": {"attributes": _attributes(resource)}, "scopeSpans": found}]
    }


def _span(span: Span, run_id: str, span_names: str) -> dict[str, Any]:
    given = {"skein.name": span.name, "skein.kind": span.kind, **span.attributes}
    if span.kind == "run":
        given["gen_ai.operation.name"] = "invoke_workflow"
        given["gen_ai.agent.name"] = span.name
        given["session.id"] = run_id
    if span.status != "ok":
        given["error.type"] = _error_type(span)
    start, end = _nanos(span.start), _nanos(span.end)
    events: list[dict[str, Any]] = []
    if span.kind == "call" and _is_model(given):
        asked, answered = given.pop("skein.request", None), given.pop("skein.answer", None)
        events += [_event(PROMPT, start, asked)] if asked is not None else []
        events += [_event(COMPLETION, end, answered)] if answered is not None else []
        given.update(_gen_ai(given))
    made: dict[str, Any] = {
        "traceId": span.trace_id,
        "spanId": span.span_id,
        "name": f"skein.{span.kind}" if span_names == "kind" else _short(span),
        "kind": CLIENT if span.kind in ("call", "retry") else INTERNAL,
        "startTimeUnixNano": start,
        "endTimeUnixNano": end,
        "attributes": _attributes(given),
        "status": _status(span),
    }
    if span.parent_span_id is not None:
        made["parentSpanId"] = span.parent_span_id
    if events:
        made["events"] = events
    return made


def _short(span: Span) -> str:
    """The name in at most `MOST_NAME` characters, with `…` where it is cut. The number of a pass
    stays at its end. No `***` of the core is cut in two."""
    name = span.name
    if len(name) <= MOST_NAME:
        return name
    number = span.attributes.get("skein.pass")
    end = "" if number is None else f" {number}"
    cut = MOST_NAME - 1 - len(end)
    while cut and name[cut - 1 : cut + 1] == "**":
        cut -= 1
    return f"{name[:cut]}…{end}"


def _nanos(moment: str) -> str:
    """ISO 8601 as nanoseconds since 1970. JSON has a 64-bit integer as text."""
    return str((datetime.fromisoformat(moment) - EPOCH) // timedelta(microseconds=1) * 1000)


def _status(span: Span) -> dict[str, Any]:
    if span.status == "ok":
        return {"code": OK}
    names = ("skein.message", "skein.reason", "skein.error_kind")
    why = next((str(span.attributes[name]) for name in names if span.attributes.get(name)), "")
    return {"code": ERROR, "message": why} if why else {"code": ERROR}


def _error_type(span: Span) -> str:
    """The reason or the kind of the error, never a message; `_OTHER` when there is none."""
    names = ("skein.reason", "skein.error_kind", "skein.failure_reason")
    return next((str(span.attributes[n]) for n in names if span.attributes.get(n)), "_OTHER")


def _is_model(given: dict[str, Any]) -> bool:
    """Whether the call is one of the contract `Model`. A call that tells its tokens, such as one
    of a decision service, is one too."""
    return _has_contract_model(given) or "skein.input_tokens" in given


def _has_contract_model(given: dict[str, Any]) -> bool:
    return str(given.get("skein.contract") or "").rpartition(":")[2] == "Model"


def _gen_ai(given: dict[str, Any]) -> dict[str, Any]:
    """The attributes that OpenTelemetry names for a call of a model."""
    settings = given.get("skein.settings") or {}
    # `skein_drivers_model.openai:OpenAIModel` is `openai`; a profile names a compatible server.
    name = str(given.get("skein.driver") or "").rpartition(":")[2]
    system = settings.get("profile") or name.removesuffix("Model").lower()
    capability = str(given.get("skein.capability") or "")
    found = {
        "gen_ai.operation.name": OPERATIONS.get(capability) if _has_contract_model(given) else None,
        "gen_ai.system": system if name.endswith("Model") else None,
        "gen_ai.request.model": settings.get("model"),
        "gen_ai.usage.input_tokens": given.get("skein.input_tokens"),
        "gen_ai.usage.output_tokens": given.get("skein.output_tokens"),
    }
    return {name: value for name, value in found.items() if value not in (None, "")}


def _event(names: tuple[str, str], at: str, content: Any) -> dict[str, Any]:
    event, attribute = names
    return {"timeUnixNano": at, "name": event, "attributes": _attributes({attribute: content})}


def _attributes(given: dict[str, Any]) -> list[dict[str, Any]]:
    """An attribute without a value is left out."""
    return [
        {"key": name, "value": _value(value)} for name, value in given.items() if value is not None
    ]


def _value(value: Any) -> dict[str, Any]:
    """An `AnyValue`. An attribute is a simple value or a list of one simple type; everything else
    goes as its JSON text, which every backend can show."""
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, int) and -(2**63) <= value < 2**63:
        return {"intValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": _double(value)}
    if isinstance(value, list) and _is_simple(value):
        return {"arrayValue": {"values": [_value(item) for item in value]}}
    if isinstance(value, list | dict):
        return {"stringValue": json.dumps(value, ensure_ascii=False)}
    return {"stringValue": str(value)}


def _double(value: float) -> float | str:
    if value != value:
        return "NaN"
    if value in (float("inf"), float("-inf")):
        return "Infinity" if value > 0 else "-Infinity"
    return value


def _is_simple(values: list[Any]) -> bool:
    kinds = {next(iter(_value(item))) for item in values if isinstance(item, str | int | float)}
    return len(kinds) <= 1 and all(isinstance(item, str | int | float) for item in values)
