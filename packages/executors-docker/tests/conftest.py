"""A fake `docker` and a fake `podman` for every test: no test here starts a real one."""

from __future__ import annotations

import contextlib
import json
import os
import shlex
import shutil
import signal
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from skein.env.config import ExecutorInstance
from skein.model.job import RunInfo, StepJob
from skein.sdk.contract import step_hash
from skein.sdk.step import Step
from skein.storage.store import open_store

from skein_executors_docker import DockerExecutor

RUN = "20261223-101112-ab12"
FAKE = Path(__file__).with_name("fake_docker.py")
PROJECT = Path(__file__).with_name("project")
CONFIGURATION = """
[project]
name = "help-desk"

[use]
steps = ["steps/"]

[drivers.model_fast]
use = "desk:Model"

[drivers.model_smart]
use = "desk:Model"

[drivers.post]
use = "desk:Post"

[config]
labels = ["billing", "login"]
channel = "#support"
alerts = "#alerts"

[executors]
order = ["local", "box"]

[executors.local]
type = "local"

[executors.box]
type = "docker"
offers = ["container"]
"""


class FakeDocker:
    """The state of the fake commands, for a test to change and to read."""

    def __init__(self, folder: Path) -> None:
        self.state = folder / "state"
        self.state.mkdir(parents=True)
        self.command, self.podman = str(folder / "docker"), str(folder / "podman")
        for name in ("docker", "podman"):
            program = folder / name
            words = shlex.join([sys.executable, str(FAKE), name])
            program.write_text(f'#!/bin/sh\nexec {words} "$@"\n')
            program.chmod(0o755)
        self.images({"skein-test:1": {}, "broken:1": {"broken": True}})

    def images(self, images: dict[str, dict[str, Any]]) -> None:
        (self.state / "images.json").write_text(json.dumps(images))

    def switch(self, name: str, on: bool = True) -> None:
        """`down`, `no-socket`, `lose-the-answer`, `out-of-memory` or `no-address`."""
        (self.state / name).touch() if on else (self.state / name).unlink()

    def calls(self, command: str | None = None) -> list[list[str]]:
        path = self.state / "calls.jsonl"
        found = (
            [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        )
        return [call for call in found if command in (None, call[0])]

    def containers(self) -> dict[str, str]:
        """The name of each container that is there, with its status."""
        paths = sorted(self.state.glob("containers/*/state.json"))
        return {path.parent.name: json.loads(path.read_text())["Status"] for path in paths}

    def volumes(self) -> list[str]:
        """The containers whose volumes without a name are there."""
        return sorted(path.name for path in self.state.glob("volumes/*"))

    def kill(self, name: str) -> None:
        """End a container from outside, as an operator does."""
        state = json.loads((self.state / "containers" / name / "state.json").read_text())
        os.killpg(state["Pid"], signal.SIGKILL)

    def close(self) -> None:
        for path in self.state.glob("containers/*/state.json"):
            with contextlib.suppress(OSError, ValueError):
                pid = json.loads(path.read_text())["Pid"]
                if pid:
                    os.killpg(pid, signal.SIGKILL)


@pytest.fixture(autouse=True)
def docker(tmp_path_factory: pytest.TempPathFactory, monkeypatch: Any) -> Iterator[FakeDocker]:
    folder = tmp_path_factory.mktemp("docker")
    fake = FakeDocker(folder)
    monkeypatch.setenv("FAKE_DOCKER_STATE", str(fake.state))
    monkeypatch.setenv("SKEIN_DOCKER_TEST_COMMAND", fake.command)
    yield fake
    fake.close()
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture(scope="session")
def tickets() -> Callable[..., Path]:
    """Makes a copy of `project/`. `rest` goes on with the table of the instance `box`."""

    def make(folder: Path, options: dict[str, str], rest: str = "") -> Path:
        shutil.copytree(PROJECT, folder, ignore=shutil.ignore_patterns("__pycache__"))
        named = ", ".join(f'{name} = "{value}"' for name, value in options.items())
        text = f"{CONFIGURATION}options = {{ {named} }}\n{rest}"
        (folder / "skein.toml").write_text(text)
        return folder

    return make


class Bench:
    """One run with a folder as its store, without an engine."""

    def __init__(self, folder: Path) -> None:
        self.project, self.runs = folder / "project", folder / "project" / ".runs"
        self.runs.mkdir(parents=True)
        self.info = RunInfo(RUN, str(self.project), f"file://{self.runs}")
        self.store = open_store(self.info.store_url, RUN)
        self.environment = dict(os.environ)
        self.count = 0

    def executor(self, access: str = "direct", mode: str = "mounted", **options: Any) -> Any:
        """A prepared executor of the fake command, unless `options` name another."""
        given = {"command": os.environ["SKEIN_DOCKER_TEST_COMMAND"], "image": "skein-test:1"}
        instance = ExecutorInstance(
            "box", "docker", options={**given, **options}, store=access, project=mode
        )
        found = DockerExecutor(instance)
        found.environment = self.environment
        found.prepare(self.info)
        return found

    def job(self, step: type[Step], timeout_s: float = 60.0, **params: Any) -> StepJob:
        self.count += 1
        definition, folder = step.to_def(), f"steps/{self.count:04}-{step.__name__.lower()}"
        return StepJob(
            job_id=f"{RUN}/{self.count}/run/1",
            run_id=RUN,
            execution=self.count,
            attempt=1,
            phase="run",
            step=definition.id,
            step_hash=step_hash(definition),
            params=params,
            inputs=[],
            error=None,
            drivers={},
            env={},
            secret_names=[],
            workdir=f"{folder}/files",
            timeout_s=timeout_s,
            dry_run=False,
            options={"logdir": f"{folder}/attempt-1"},
        )


@pytest.fixture
def bench(tmp_path: Path) -> Bench:
    return Bench(tmp_path)
