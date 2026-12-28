"""What a span becomes in OTLP."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest
from skein.sdk.tracers import SPAN_KINDS, Span

from skein_tracing_otlp import Otlp

TRACE = "0af7651916cd43dd8448eb211c80319c"
MODEL = "skein_drivers_model.contract:Model"


def span(kind: str = "line", status: str = "ok", number: int = 1, **attributes: Any) -> Span:
    return Span(
        TRACE,
        f"{number:016x}",
        f"{number + 1:016x}",
        kind,
        "the name",
        "2026-12-24T10:00:00.000001+00:00",
        "2026-12-24T10:00:01.500000+00:00",
        status,
        {f"skein.{name}": value for name, value in attributes.items()},
    )


@pytest.fixture
def send(receiver: Any) -> Any:
    def send(*spans: Span, **settings: Any) -> list[dict[str, Any]]:
        given = {"endpoint": receiver.url, "run_dir": "/runs/20261224-100000-abcd", **settings}
        Otlp().export(spans, given)
        found: list[dict[str, Any]] = receiver.spans()
        return found

    return send


def test_the_names_and_the_kinds(send: Any, values: Any) -> None:
    found = send(*(span(kind, number=n) for n, kind in enumerate(SPAN_KINDS, 1)))
    assert [(s["name"], values(s)["skein.kind"]) for s in found] == [
        ("the name", kind) for kind in SPAN_KINDS
    ]


def test_the_names_by_kind(send: Any, values: Any) -> None:
    spans = (span(kind, number=n) for n, kind in enumerate(SPAN_KINDS, 1))
    found = send(*spans, span_names="kind")
    assert [(s["name"], s["kind"]) for s in found] == [
        ("skein.run", 1),
        ("skein.branch", 1),
        ("skein.line", 1),
        ("skein.attempt", 1),
        ("skein.call", 3),
        ("skein.retry", 3),
    ]
    assert {values(s)["skein.name"] for s in found} == {"the name"}


def test_ids_and_times(send: Any) -> None:
    start, end = "1970-01-01T01:00:00+01:00", "1970-01-01T00:00:00.000002Z"
    root = Span(TRACE, "a" * 16, None, "run", "f", start, end, "ok")
    child, top = send(span(), root)
    assert (child["traceId"], child["spanId"]) == (TRACE, f"{1:016x}")
    assert child["parentSpanId"] == f"{2:016x}" and "parentSpanId" not in top
    assert child["startTimeUnixNano"] == "1798106400000001000"
    assert child["endTimeUnixNano"] == "1798106401500000000"
    assert (top["startTimeUnixNano"], top["endTimeUnixNano"]) == ("0", "2000")


def test_one_resource_for_the_run(send: Any, receiver: Any, values: Any) -> None:
    send(span(), span(number=5), service_name="pet-shop")
    (request,) = receiver.got
    (resource,) = request.body["resourceSpans"]
    assert values(resource["resource"]) == {
        "service.name": "pet-shop",
        "skein.run_id": "20261224-100000-abcd",
    }
    send(span())
    assert values(receiver.got[1].body["resourceSpans"][0]["resource"])["service.name"] == "skein"


def test_the_values_of_attributes(send: Any, values: Any) -> None:
    given: dict[str, Any] = {
        "text": "Grüße 🧵",
        "yes": True,
        "count": 7,
        "huge": 2**70,
        "part": 1.5,
        "nan": float("nan"),
        "names": ["a", "b"],
        "none": None,
        "empty": [],
        "mixed": [1, "a", None],
        "deep": {"model": "small", "retry": {"max": 3}, "word": "ß"},
        "rows": [{"a": 1}],
        "half": "\ud800",
    }
    (found,) = send(span(**given))
    shown = values(found)
    assert shown.pop("skein.name") == "the name"
    assert shown.pop("skein.kind") == "line"
    assert shown == {
        "skein.text": "Grüße 🧵",
        "skein.yes": True,
        "skein.count": 7,
        "skein.huge": str(2**70),
        "skein.part": 1.5,
        "skein.nan": "NaN",
        "skein.names": ["a", "b"],
        "skein.empty": [],
        "skein.mixed": '[1, "a", null]',
        "skein.deep": '{"model": "small", "retry": {"max": 3}, "word": "ß"}',
        "skein.rows": '[{"a": 1}]',
        "skein.half": "?",
    }


@pytest.mark.parametrize(
    ("attributes", "message"),
    [
        ({"message": "it broke", "reason": "error"}, "it broke"),
        ({"reason": "timeout"}, "timeout"),
        ({"error_kind": "unavailable"}, "unavailable"),
        ({}, None),
    ],
)
def test_an_error_says_why(send: Any, attributes: dict[str, Any], message: str | None) -> None:
    (found,) = send(span(status="error", **attributes))
    assert found["status"] == ({"code": 2} if message is None else {"code": 2, "message": message})


def test_a_span_that_is_ok(send: Any) -> None:
    (found,) = send(span(reason="none"))
    assert found["status"] == {"code": 1}


def test_a_call_of_a_model(send: Any, values: Any) -> None:
    prompt = {"prompt": "Grüße?", "system": "Be short."}
    (found,) = send(
        span(
            "call",
            contract=MODEL,
            driver="skein_drivers_model.openai:OpenAIModel",
            settings={"model": "small-1", "profile": ""},
            input_tokens=12,
            output_tokens=3,
            content="steps/0001-ask/attempt-1/calls/1.json",
            request=prompt,
            answer={"text": "Hallo."},
        )
    )
    shown = values(found)
    assert shown["gen_ai.system"] == "openai"
    assert shown["gen_ai.request.model"] == "small-1"
    assert shown["gen_ai.usage.input_tokens"] == 12
    assert shown["gen_ai.usage.output_tokens"] == 3
    assert shown["skein.content"].endswith("calls/1.json")  # the whole text is in the store
    # the content is in the events, and only there
    assert not {"skein.request", "skein.answer"} & shown.keys()
    asked, answered = found["events"]
    assert (asked["name"], answered["name"]) == (
        "gen_ai.content.prompt",
        "gen_ai.content.completion",
    )
    assert json.loads(values(asked)["gen_ai.prompt"]) == prompt
    assert "Grüße" in values(asked)["gen_ai.prompt"]
    assert json.loads(values(answered)["gen_ai.completion"]) == {"text": "Hallo."}
    assert asked["timeUnixNano"] == found["startTimeUnixNano"]
    assert answered["timeUnixNano"] == found["endTimeUnixNano"]


def test_a_prompt_that_the_core_has_cut_stays_as_it_is(send: Any, values: Any) -> None:
    (found,) = send(span("call", contract=MODEL, request='{"prompt": "wor', answer="Hal"))
    asked, answered = found["events"]
    assert values(asked) == {"gen_ai.prompt": '{"prompt": "wor'}
    assert values(answered) == {"gen_ai.completion": "Hal"}


def test_a_model_without_content_or_answer(send: Any, values: Any) -> None:
    meta, failed = send(
        span("call", contract=MODEL, input_tokens=1),
        span("call", "error", 5, contract=MODEL, request={"prompt": "a"}, error_kind="timeout"),
    )
    assert "events" not in meta
    assert [event["name"] for event in failed["events"]] == ["gen_ai.content.prompt"]
    assert "gen_ai.usage.input_tokens" not in values(failed)


@pytest.mark.parametrize(
    ("driver", "settings", "system"),
    [
        ("skein_drivers_model.anthropic:AnthropicModel", {}, "anthropic"),
        ("skein_drivers_model.openai:OpenAIModel", {"profile": "ollama"}, "ollama"),
        ("drivers:Model", {}, None),
        ("fake:fixtures/model.yaml", None, None),
        (None, None, None),
    ],
)
def test_the_system_of_a_model(
    send: Any, values: Any, driver: str | None, settings: Any, system: str | None
) -> None:
    (found,) = send(span("call", contract=MODEL, driver=driver, settings=settings))
    assert values(found).get("gen_ai.system") == system


def test_a_call_that_tells_its_tokens_is_one_of_a_model(send: Any, values: Any) -> None:
    """A decision service has a contract of its own, and tells its tokens too."""
    contract, driver = (
        "skein_drivers_decide.contract:Decide",
        "skein_drivers_model.gemini:GeminiModel",
    )
    asked = {"prompt": "a"}
    (found,) = send(span("call", contract=contract, driver=driver, input_tokens=4, request=asked))
    assert values(found)["gen_ai.system"] == "gemini"
    assert values(found)["gen_ai.usage.input_tokens"] == 4
    assert [event["name"] for event in found["events"]] == ["gen_ai.content.prompt"]


def test_a_call_of_another_driver_keeps_its_content_as_attributes(send: Any, values: Any) -> None:
    contract = "skein_drivers_http.contract:Http"
    (found,) = send(span("call", contract=contract, request={"path": "/a"}, answer="yes"))
    shown = values(found)
    assert not [name for name in shown if name.startswith("gen_ai.")] and "events" not in found
    assert (shown["skein.request"], shown["skein.answer"]) == ('{"path": "/a"}', "yes")


def test_only_a_call_has_the_attributes_of_a_model(send: Any, values: Any) -> None:
    """A run and an attempt have the sum of the tokens in `skein.metrics`."""
    (found,) = send(span("run", input_tokens=4))
    named = {name for name in values(found) if name.startswith("gen_ai.")}
    assert named == {"gen_ai.operation.name", "gen_ai.agent.name"}  # those of a workflow


def test_the_attributes_of_the_run(send: Any, values: Any) -> None:
    run, line = send(span("run"), span(number=5))
    shown = values(run)
    assert shown["gen_ai.operation.name"] == "invoke_workflow"
    assert shown["gen_ai.agent.name"] == "the name"
    assert shown["session.id"] == "20261224-100000-abcd"
    assert not {"gen_ai.operation.name", "gen_ai.agent.name", "session.id"} & values(line).keys()


@pytest.mark.parametrize(
    ("contract", "capability", "operation"),
    [
        (MODEL, "complete", "chat"),
        (MODEL, "structured", "chat"),
        (MODEL, "embed", "embeddings"),
        (MODEL, "other", None),
        ("drivers:Notes", "complete", None),
    ],
)
def test_the_operation_of_a_call(
    send: Any, values: Any, contract: str, capability: str, operation: str | None
) -> None:
    (found,) = send(span("call", contract=contract, capability=capability))
    assert values(found).get("gen_ai.operation.name") == operation


@pytest.mark.parametrize(
    ("attributes", "kind"),
    [
        ({"reason": "timeout", "message": "a long text"}, "timeout"),
        ({"error_kind": "rate_limit"}, "rate_limit"),
        ({"failure_reason": "loop_cap"}, "loop_cap"),
        ({}, "_OTHER"),
    ],
)
def test_the_type_of_an_error(
    send: Any, values: Any, attributes: dict[str, Any], kind: str
) -> None:
    failed, passed = send(span(status="error", **attributes), span(number=5, **attributes))
    assert values(failed)["error.type"] == kind and "error.type" not in values(passed)


@pytest.mark.parametrize("value", ["", "Name", "both"])
def test_a_wrong_setting_of_the_names(send: Any, receiver: Any, value: str) -> None:
    with pytest.raises(ValueError, match='span_names must be "name" or "kind"'):
        send(span(), span_names=value)
    assert not receiver.got


@pytest.mark.parametrize("letter", ["a", "ß", "詩", "🧵"])
def test_a_name_of_200_characters_stays_and_one_of_201_is_cut(
    send: Any, values: Any, letter: str
) -> None:
    fits, long = letter * 200, letter * 201
    first, second = send(replace(span(), name=fits), replace(span(number=5), name=long))
    assert first["name"] == fits
    assert second["name"] == letter * 199 + "…" and len(second["name"]) == 200
    assert values(second)["skein.name"] == long


def test_the_passes_of_a_long_scenario_stay_different(send: Any) -> None:
    scenario = "long " * 60
    passes: list[dict[str, Any]] = [{"pass": 1}, {"pass": 12}]
    found = send(
        *(replace(span("branch", **given), name=f"{scenario}{given['pass']}") for given in passes)
    )
    assert [s["name"] for s in found] == [f"{scenario[:197]}… 1", f"{scenario[:196]}… 12"]


@pytest.mark.parametrize(("before", "mask"), [(196, "***"), (197, ""), (198, ""), (199, "")])
def test_a_mask_is_not_cut_in_two(send: Any, before: int, mask: str) -> None:
    (found,) = send(replace(span(), name="a" * before + "***" + "b" * 20))
    assert found["name"] == "a" * before + mask + "…"
