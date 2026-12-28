"""Whole runs of `project/`: what the receiver has when the run is over."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

PROJECT = Path(__file__).with_name("project")
SECRET, TOKEN = "poem-key-9x7", "otlp-token-9x7"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(PROJECT, tmp_path / "poems", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path / "poems"


def run(
    root: Path,
    endpoint: str,
    first: str = "rain",
    passes: bool = True,
    flow: str = "poems",
    secret: str = SECRET,
    **settings: str,
) -> tuple[str, Path]:
    """A run that must pass, or fail: what it said, and its folder."""
    start = "SKEIN_SERVICES__TRACING__"
    environment = {
        f"{start}ENDPOINT": endpoint,
        f"{start}HEADERS": f"x-key={TOKEN}",
        "POEM_KEY": secret,
        **{f"{start}{name.upper()}": value for name, value in settings.items()},
    }
    program = str(Path(sys.executable).with_name("skein"))
    done = subprocess.run(
        [program, "run", f"flows/{flow}.skein", "--input", f"first={first}"],
        cwd=root,
        env={**os.environ, **environment},
        capture_output=True,
        text=True,
        timeout=100,
        check=False,
    )
    said = done.stdout + done.stderr
    assert (done.returncode == 0) is passes, said
    (folder,) = [path.parent for path in root.glob(".runs/*/run.json")]
    return said, folder


def warning(folder: Path) -> str:
    """The one warning of the core in the log of the run."""
    log = folder.parents[1] / "logs" / "poems" / f"{folder.name}.jsonl"
    records = [json.loads(line) for line in log.read_text().splitlines()]
    (found,) = [r for r in records if r["level"] == "warning" and r["source"] == "core"]
    return str(found["message"])


def files(folder: Path) -> str:
    paths = [path for path in folder.rglob("*") if path.is_file()]
    return "\n".join(path.read_text(errors="replace") for path in paths)


def test_the_tree_of_a_run(root: Path, receiver: Any, values: Any) -> None:
    _, folder = run(root, receiver.url, span_names="kind")
    spans = receiver.spans()
    assert Counter(span["name"] for span in spans) == {
        "skein.run": 1,
        "skein.branch": 3,  # the main one, and one for each pass
        "skein.line": 4,
        "skein.attempt": 3,
        "skein.call": 6,
        "skein.retry": 3,
    }
    known = {span["spanId"]: span for span in spans}
    assert len(known) == len(spans)
    inside = {(span["name"], known[span["parentSpanId"]]["name"]) for span in spans[:-1]}
    assert inside == {
        ("skein.branch", "skein.run"),
        ("skein.branch", "skein.branch"),
        ("skein.line", "skein.branch"),
        ("skein.attempt", "skein.line"),
        ("skein.call", "skein.attempt"),
        ("skein.retry", "skein.call"),
    }
    assert spans[-1]["name"] == "skein.run" and "parentSpanId" not in spans[-1]
    summary = json.loads((folder / "run.json").read_text())
    assert {span["traceId"] for span in spans} == {summary["trace_id"]}
    resources = [got.body["resourceSpans"][0]["resource"] for got in receiver.got]
    assert all(
        values(resource) == {"service.name": "poems", "skein.run_id": folder.name}
        for resource in resources
    )
    assert {got.headers["x-key"] for got in receiver.got} == {TOKEN}


def test_the_names_say_what_ran(root: Path, receiver: Any, values: Any) -> None:
    _, folder = run(root, receiver.url, first="words of a user")
    spans = receiver.spans()
    assert Counter((values(span)["skein.kind"], span["name"]) for span in spans) == {
        ("run", "poems"): 1,
        ("branch", "root"): 1,
        ("branch", "Write one 1"): 1,
        ("branch", "Write one 2"): 1,
        ("line", "write"): 3,
        ("line", "RUN Write one"): 1,
        ("attempt", "run 1"): 3,
        ("call", "model.complete"): 3,
        ("call", "notes.add"): 3,
        ("retry", "try 2"): 3,
    }
    assert values(spans[-1])["session.id"] == folder.name


def test_no_secret_is_in_a_name(root: Path, receiver: Any) -> None:
    """In the name of the flow, of a scenario, of a step and of a binding."""
    secret = "zzsecretzz"
    flow = root / "flows" / "poems.skein"
    flow.write_text(flow.read_text().replace("Write one", f"Write {secret}"))
    flow.rename(flow.with_name(f"{secret}.skein"))
    steps = root / "steps" / "poems.py"
    text = steps.read_text().replace("def write(", f"def {secret}(")
    text = text.replace('"model": ["complete"]', f'"{secret}": ["complete"]')
    steps.write_text(text.replace("drivers.model.", f"drivers.{secret}."))
    config = root / "skein.toml"
    config.write_text(config.read_text().replace("[drivers.model]", f"[drivers.{secret}]"))
    settings = root / "config" / "drivers" / "model.yaml"
    settings.rename(settings.with_name(f"{secret}.yaml"))
    run(root, receiver.url, flow=secret, secret=secret)
    names = {span["name"] for span in receiver.spans()}
    assert {"***", "RUN Write ***", "Write *** 1", "***.complete"} <= names
    assert secret not in json.dumps([got.body for got in receiver.got])


def test_a_wrong_setting_of_the_names_does_not_fail_the_run(root: Path, receiver: Any) -> None:
    _, folder = run(root, receiver.url, span_names="short")
    assert 'span_names must be "name" or "kind"' in warning(folder)
    assert not receiver.got


def test_the_calls_of_the_model(root: Path, receiver: Any, values: Any) -> None:
    run(root, receiver.url)
    calls = [span for span in receiver.spans() if values(span)["skein.kind"] == "call"]
    asked = [span for span in calls if values(span)["skein.binding"] == "model"]
    noted = [span for span in calls if values(span)["skein.binding"] == "notes"]
    assert (len(asked), len(noted)) == (3, 3)
    for span in asked:
        shown = values(span)
        assert (shown["gen_ai.system"], shown["gen_ai.request.model"]) == ("echo", "echo-1")
        assert shown["gen_ai.usage.input_tokens"] == 5
        assert shown["gen_ai.usage.output_tokens"] == 5
        prompt, completion = span["events"]
        assert "a poem about" in values(prompt)["gen_ai.prompt"]
        assert "A POEM ABOUT" in values(completion)["gen_ai.completion"]
    assert not any("events" in span or "skein.request" in values(span) for span in noted)


def test_a_call_of_the_model_that_told_no_tokens(root: Path, receiver: Any, values: Any) -> None:
    """The contract says that it is one of a model: no answer came, so no tokens were told."""
    config = root / "skein.toml"
    config.write_text(config.read_text().replace("drivers:EchoModel", "drivers:SilentModel"))
    run(root, receiver.url, passes=False)
    calls = [span for span in receiver.spans() if values(span)["skein.kind"] == "call"]
    assert calls
    for span in calls:
        shown = values(span)
        assert shown["skein.contract"] == "drivers:Model" and span["status"]["code"] == 2
        assert (shown["gen_ai.system"], shown["gen_ai.request.model"]) == ("silent", "echo-1")
        assert "gen_ai.usage.input_tokens" not in shown and "skein.request" not in shown
        (prompt,) = span["events"]
        assert "a poem about" in values(prompt)["gen_ai.prompt"]


def test_no_secret_goes_out_or_stays_in_the_run(root: Path, receiver: Any) -> None:
    said, folder = run(root, receiver.url)
    sent = json.dumps([got.body for got in receiver.got])
    assert "*** a poem about" in sent
    for text in (sent, said, files(folder)):
        assert SECRET not in text and TOKEN not in text


def test_a_long_prompt_is_cut_and_the_span_names_its_file(
    root: Path, receiver: Any, values: Any
) -> None:
    _, folder = run(root, receiver.url, first="wind " * 300)
    (span,) = [span for span in receiver.spans() if "wind" in json.dumps(span.get("events", []))]
    prompt = values(span["events"][0])["gen_ai.prompt"]
    assert prompt.startswith('{"prompt": "*** a poem') and len(prompt.encode()) == 200
    kept = json.loads((folder / values(span)["skein.content"]).read_text())
    assert kept["request"] == prompt and kept["full_bytes"]["request"] > 1500


def test_a_receiver_that_fails_for_a_while_gets_everything(
    root: Path, receiver: Any, answer: Any
) -> None:
    receiver.answers = [answer(503, b"starting"), answer(503, b"starting")]
    _, folder = run(root, receiver.url)
    assert [got.body for got in receiver.got[:1]] and receiver.answers == []
    assert len({span["spanId"] for span in receiver.spans()}) == 20
    report = json.loads((folder / "tracing.json").read_text())
    assert (report["failed"], report["unsent"]) == (2, 0)


def test_a_batch_that_is_too_large_does_not_stop_the_others(
    root: Path, receiver: Any, answer: Any
) -> None:
    config = root / "skein.toml"
    topics = json.dumps([f"topic {number}" for number in range(20)])
    config.write_text(config.read_text().replace('["sea", "sun"]', topics))
    receiver.answers = [answer(413, f"too large, {TOKEN}".encode())]
    said, folder = run(root, receiver.url)
    refused, *taken = [
        [span["spanId"] for span in got.body["resourceSpans"][0]["scopeSpans"][0]["spans"]]
        for got in receiver.got
    ]
    arrived = [span for batch in taken for span in batch]
    assert len(arrived) == len(set(arrived)) and not set(arrived) & set(refused)
    assert len(arrived) + len(refused) == 8 + 6 * 20  # six for each pass
    report = json.loads((folder / "tracing.json").read_text())
    assert (report["lost"], report["failed"], report["unsent"]) == (len(refused), 0, 0)
    shown = warning(folder)
    assert f"{len(refused)} spans were lost" in shown and "answered 413" in shown
    assert "too large, ***" in shown and TOKEN not in said + files(folder)


def test_a_run_says_how_many_spans_were_rejected(root: Path, receiver: Any, answer: Any) -> None:
    partial = {"partialSuccess": {"rejectedSpans": "1", "errorMessage": "too old"}}
    receiver.answers = [answer(200, json.dumps(partial).encode())]
    _, folder = run(root, receiver.url)
    shown = warning(folder)
    assert "1 span was lost" in shown and "too old" in shown
    assert len(receiver.spans()) == 20  # each once
    assert json.loads((folder / "tracing.json").read_text())["lost"] == 1


def test_a_run_passes_without_its_receiver(root: Path, receiver: Any, answer: Any) -> None:
    refused = answer(401, f"who is {TOKEN}?".encode())
    receiver.answers = [refused] * 100
    said, folder = run(root, receiver.url)
    report = json.loads((folder / "tracing.json").read_text())
    assert report["unsent"] == 20
    assert "answered 401" in report["error"] and "who is ***?" in report["error"]
    assert TOKEN not in said + files(folder)
