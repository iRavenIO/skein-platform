"""The workflows on GitHub: the tests run `make check`, and only a tag publishes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def _load(path: Path) -> dict[str, Any]:
    # BaseLoader keeps `on` a text; YAML 1.1 reads it as true.
    data: dict[str, Any] = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    return data


def test_a_pull_request_runs_the_tests_and_only_a_tag_publishes() -> None:
    tests = _load(WORKFLOWS / "ci.yml")
    assert set(tests["on"]) == {"pull_request", "workflow_call", "workflow_dispatch"}
    # Code of a stranger runs here: it can read the repository and nothing more.
    assert tests["permissions"] == {"contents": "read"}
    assert "secrets." not in (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert set(_load(WORKFLOWS / "release.yml")["on"]) == {"push", "workflow_dispatch"}
    assert set(_load(WORKFLOWS / "release.yml")["on"]["push"]) == {"tags"}


def test_nothing_is_published_before_the_tests_pass() -> None:
    jobs = _load(WORKFLOWS / "release.yml")["jobs"]
    assert jobs["tests"]["uses"] == "./.github/workflows/ci.yml"
    assert "tests" in jobs["publish"]["needs"]


def test_the_workflow_runs_make_check() -> None:
    steps = _load(WORKFLOWS / "ci.yml")["jobs"]["check"]["steps"]
    assert any(step.get("run") == "make check" for step in steps)
