"""The workflow on GitHub starts by hand only and runs the same checks as `make check`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def _load(path: Path) -> dict[str, Any]:
    # BaseLoader keeps `on` a text; YAML 1.1 reads it as true.
    data: dict[str, Any] = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    return data


def test_every_workflow_starts_by_hand_only() -> None:
    files = [*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]
    assert files
    for path in files:
        assert _load(path)["on"] == {"workflow_dispatch": ""}, path.name


def test_the_workflow_runs_make_check() -> None:
    steps = _load(WORKFLOWS / "ci.yml")["jobs"]["check"]["steps"]
    assert any(step.get("run") == "make check" for step in steps)
