"""Whole runs: one line of a flow goes into a container, the others stay beside the engine."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from skein import Skein

INPUTS = {"help": "data/help.md", "tickets": "data/tickets.csv"}
FLAGS = ("--cpus", "--memory", "--gpus")


@pytest.mark.parametrize("mode", ["mounted", "snapshot", "image"])
def test_the_tickets(
    tmp_path: Path, docker: Any, tickets: Any, monkeypatch: Any, mode: str
) -> None:
    options = {"command": docker.command, "image": "skein-test:1"}
    rest = f'project = "{mode}"\n'
    if mode != "mounted":
        rest += f'store = "sync"\n\n[store]\nurl = "memory://flow-{uuid4().hex}"\n'
    if mode == "image":
        inside = tickets(tmp_path / "image", options)
        docker.images({"skein-test:1": {"env": {"SKEIN_PROJECT_ROOT": str(inside)}}})
    root = tickets(tmp_path / "tickets", options, rest)
    monkeypatch.chdir(root)
    run = Skein(root).run("flows/answer-tickets.skein", INPUTS)
    assert run.status == "passed", run.explain()

    calls = docker.calls("run")
    assert len(calls) == 2  # two tickets have a clear label, and each has one line in a container
    names = {call[call.index("--name") + 1] for call in calls}
    assert len(names) == 2 and all(name.startswith(f"{run.id}.") for name in names)
    assert all(("--mount" in call) == (mode == "mounted") for call in calls)
    assert docker.containers() == {}
    outbox = (root / ".runs/outbox.jsonl").read_text().splitlines()
    kinds = sorted(json.loads(line)["kind"] for line in outbox)
    assert kinds == ["issue", "mail", "mail", "message"]


def test_the_plan_says_where_the_line_runs(tmp_path: Path, tickets: Any, monkeypatch: Any) -> None:
    root = tickets(tmp_path / "tickets", {"image": "skein-test:1"})
    monkeypatch.chdir(root)
    planned = Skein(root).plan("flows/answer-tickets.skein", INPUTS)
    assert planned.plan is not None and planned.problems == ()
    (line,) = [line for line in planned.plan.lines if line.executor == "box"]
    assert line.ref_name == "draft" and line.not_enforced == ()


SIZES = """FLOW: Two sizes

  THEN time passes
    AS [small]
    REQUIRES a box [container]
  THEN time passes
    AS [large]
    REQUIRES a box [container] AND a big one [size:large]
"""
QUICK = '''
from skein import Result, then


@then("time passes")
def time_passes(ctx):
    """Take no time."""
    return Result(0)
'''


def test_two_lines_with_different_tags(
    tmp_path: Path, docker: Any, tickets: Any, monkeypatch: Any
) -> None:
    """One instance: the line with the tag gets its settings, the other keeps the options."""
    options = {"command": docker.command, "image": "skein-test:1", "cpu": "1", "memory": "1g"}
    rest = '\n[executors.box.tags."size:large"]\ncpu = 4\ngpus = "all"\n'
    root = tickets(tmp_path / "tickets", options, rest)
    text = (root / "skein.toml").read_text()
    offers = 'offers = ["container"'
    assert offers in text
    (root / "skein.toml").write_text(text.replace(offers, f'{offers}, "size:large"'))
    (root / "steps/quick.py").write_text(QUICK)
    (root / "flows/sizes.skein").write_text(SIZES)
    monkeypatch.chdir(root)
    run = Skein(root).run("flows/sizes.skein")
    assert run.status == "passed", run.explain()

    small, large = docker.calls("run")  # in the order of the lines
    found = [
        {flag: call[call.index(flag) + 1] for flag in FLAGS if flag in call}
        for call in (small, large)
    ]
    assert found == [
        {"--cpus": "1", "--memory": "1g"},
        {"--cpus": "4", "--memory": "1g", "--gpus": "all"},
    ]


SLOW = '''
from skein import Result, then


@then("time passes", outputs={"text": str}, timeout="60s")
def time_passes(ctx):
    """Take a while."""
    import time

    time.sleep(4)
    return Result(0, outputs={"text": "done"})
'''


def test_a_resume_waits_for_the_container(tmp_path: Path, docker: Any, tickets: Any) -> None:
    """The engine dies while the job runs. The next one finds the container and starts none."""
    root = tickets(tmp_path / "tickets", {"command": docker.command, "image": "skein-test:1"})
    (root / "steps/slow.py").write_text(SLOW)
    flow = "FLOW: Slow\n\n  THEN time passes\n    AS [slow]\n    REQUIRES a box [container]\n"
    (root / "flows/slow.skein").write_text(flow)
    skein = str(Path(sys.executable).with_name("skein"))
    engine = subprocess.Popen(
        [skein, "run", "flows/slow.skein"],
        cwd=root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    until = time.monotonic() + 30
    while "running" not in docker.containers().values():
        assert time.monotonic() < until and engine.poll() is None
        time.sleep(0.05)
    os.killpg(engine.pid, signal.SIGKILL)
    engine.wait()
    resumed = subprocess.run(
        [skein, "resume", "last"], cwd=root, capture_output=True, text=True, timeout=60, check=False
    )
    assert resumed.returncode == 0, resumed.stdout + resumed.stderr
    assert len(docker.calls("run")) == 1 and docker.containers() == {}
