"""The executor with a real Docker or Podman: the core's contract suite and the flow of the
tickets, in each project mode.

The test builds an image with the installed `skein`, makes a network, and starts a store in a
container. With `SKEIN_DOCKER_LIVE_PROJECT` it takes the image that `skein image build` made for
that project instead, and adds only its store and the project of the tickets.

Everything it makes has a name that starts with `skein-test-`. It removes all of it at the end, and
fails when a container of a job is left."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Iterator
from importlib.metadata import distribution
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
import skein
from skein import Skein
from skein.env.config import ExecutorInstance
from skein.sdk.stores import load_store
from skein.testing import executor_contract, store_contract

from skein_executors_docker import DockerExecutor, executor

pytestmark = pytest.mark.live

STORE = Path(__file__).with_name("skein_live_store.py")
COMMAND = "SKEIN_DOCKER_LIVE_COMMAND"  # which command to use; without it, the first that answers
BUILT = os.environ.get("SKEIN_DOCKER_LIVE_PROJECT")  # a project with an image and its uv.lock
OURS = "skein-test-"  # in front of the name of everything that this test makes
NAME = f"{OURS}{uuid4().hex[:8]}"  # of the images, the network and the container of the store
FLOW = f"{NAME}-flow"  # the image for the flow of the tickets
DOCKERFILE = f"""FROM python:{sys.version_info.major}.{sys.version_info.minor}-slim
RUN pip install --no-cache-dir "pyyaml>=6"
COPY packages /packages
COPY project /project
ENV PYTHONPATH=/packages
ENV SKEIN_PROJECT_ROOT=/project
"""
ON_TOP = """FROM {image}
COPY packages /packages
COPY project /project
ENV PYTHONPATH=/packages
ENV SKEIN_PROJECT_ROOT=/project
"""
# The projects of the contract suite have no uv.lock, and a worker of the image refuses that.
FOR_ANY_LOCK = "ENV SKEIN_LOCK_HASH=\n"


def _free_port() -> int:
    with socket.socket() as place:
        place.bind(("127.0.0.1", 0))
        port: int = place.getsockname()[1]
        return port


PORT = _free_port()
STORE_URL = f"skein-live://contract?at=127.0.0.1:{PORT}&at={NAME}:{PORT}"
chosen: dict[str, str] = {}  # "command": set when the place is ready


def _ask(command: str, *words: str, seconds: float = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [command, *words], capture_output=True, text=True, timeout=seconds, check=False
    )


def _do(*words: str, seconds: float = 60) -> str:
    done = _ask(chosen["command"], *words, seconds=seconds)
    assert done.returncode == 0, f"{words[0]}: {done.stderr}"
    return done.stdout


def _command() -> str:
    names = [os.environ[COMMAND]] if COMMAND in os.environ else ["docker", "podman"]
    for name in names:
        try:
            if _ask(name, "version").returncode == 0:
                return name
        except (OSError, subprocess.SubprocessError):
            continue
    pytest.skip(f"no answer from {' or '.join(names)}")


def _built_image(project: Path) -> str:
    """The name in `skein.toml`, as `skein image build` says to write it there."""
    instances = tomllib.loads((project / "skein.toml").read_text())["executors"].values()
    found = [i["options"]["image"] for i in instances if isinstance(i, dict) and "options" in i]
    assert len(found) == 1, f"one instance with an image, not {len(found)}, in {project}"
    return str(found[0])


def _project(folder: Path, tickets: Any, rest: str = "") -> Path:
    """The project of the tickets, with the `uv.lock` that its image was built from."""
    root: Path = tickets(folder, options(FLOW), rest)
    if BUILT:
        shutil.copy(Path(BUILT) / "uv.lock", root)
    return root


def _packages(folder: Path) -> None:
    """The plugin of the store, as an installed package: a module and its entry point."""
    info = folder / "skein_live_store-0.1.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Metadata-Version: 2.1\nName: skein-live-store\nVersion: 0.1\n")
    (info / "entry_points.txt").write_text(
        "[skein.stores]\nskein-live = skein_live_store:LiveStore\n"
    )
    shutil.copy(STORE, folder)


@pytest.fixture(autouse=True)
def docker() -> None:
    """In place of the stand-in that the other tests of this package get."""


@pytest.fixture(scope="module", autouse=True)
def place(tmp_path_factory: pytest.TempPathFactory, tickets: Any) -> Iterator[None]:
    chosen["command"] = _command()
    folder = tmp_path_factory.mktemp("live")
    plugin, context = folder / "plugin", folder / "context"
    _packages(plugin)
    shutil.copytree(plugin, context / "packages")
    if not BUILT:
        installed = Path(skein.__file__).parent
        unwanted = shutil.ignore_patterns("__pycache__")
        shutil.copytree(installed, context / "packages/skein", ignore=unwanted)
        info = Path(str(distribution("skein-core").locate_file("")))
        for found in info.glob("skein-*.dist-info"):
            shutil.copytree(found, context / "packages" / found.name)
    _project(context / "project", tickets)
    recipe = ON_TOP.format(image=_built_image(Path(BUILT))) if BUILT else DOCKERFILE
    images = {FLOW: recipe, NAME: recipe + (FOR_ANY_LOCK if BUILT else "")}

    patch = pytest.MonkeyPatch()
    # The workers beside the engine read the same variable.
    patch.setenv("PYTHONPATH", str(plugin))
    patch.syspath_prepend(str(plugin))
    plain = executor.container_name
    patch.setattr(executor, "container_name", lambda job_id: OURS + plain(job_id))
    try:
        for tag, text in images.items():
            (context / "Dockerfile").write_text(text)
            _do("build", "--tag", tag, str(context), seconds=1200)
        _do("network", "create", NAME)
        publish = ["--publish", f"127.0.0.1:{PORT}:{PORT}"]
        server = ["python", "-m", "skein_live_store", str(PORT)]
        _do("run", "--detach", "--name", NAME, "--network", NAME, *publish, NAME, *server)
        _wait_for_the_store()
        yield
        left = _do("ps", "--all", "--filter", f"network={NAME}", "--format", "{{.Names}}").split()
        assert left == [NAME], f"containers that are left: {left}"
    finally:
        patch.undo()
        left = _ask(
            chosen["command"], "ps", "--all", "--filter", f"network={NAME}",
            "--format", "{{.Names}}",
        ).stdout.split()  # fmt: skip
        for name in {*left, NAME}:
            _ask(chosen["command"], "rm", "--force", "--volumes", name)
        _ask(chosen["command"], "network", "rm", NAME)
        for tag in images:
            _ask(chosen["command"], "image", "rm", tag)


def _wait_for_the_store() -> None:
    plugin, reason = load_store("skein-live")
    assert plugin is not None, reason
    until = time.monotonic() + 60
    while True:
        try:
            plugin.open(STORE_URL, {})
            return
        except OSError:
            assert time.monotonic() < until, _ask(chosen["command"], "logs", NAME).stderr
            time.sleep(0.5)


def options(image: str = NAME) -> dict[str, str]:
    return {"command": chosen["command"], "image": image, "network": NAME}


def make(store: str, project: str) -> Callable[[], DockerExecutor]:
    return lambda: DockerExecutor(
        ExecutorInstance("box", "docker", options=options(), store=store, project=project)
    )


def _root() -> Any:
    plugin, reason = load_store("skein-live")
    assert plugin is not None, reason
    return plugin.open(STORE_URL, {})


TestTheStoreOfThisTest = store_contract(_root)
TestMounted = executor_contract(make("direct", "mounted"))
TestSnapshot = executor_contract(make("sync", "snapshot"), store_url=STORE_URL)
TestImage = executor_contract(make("sync", "image"), store_url=STORE_URL)


@pytest.mark.parametrize("mode", ["mounted", "snapshot", "image"])
def test_the_flow_of_the_tickets(tmp_path: Path, monkeypatch: Any, tickets: Any, mode: str) -> None:
    rest = f'project = "{mode}"\n'
    if mode != "mounted":
        url = STORE_URL.replace("contract", f"flow-{mode}")
        rest += f'store = "sync"\n\n[store]\nurl = "{url}"\n'
    root = _project(tmp_path / "tickets", tickets, rest)
    monkeypatch.chdir(root)
    inputs = {"help": "data/help.md", "tickets": "data/tickets.csv"}
    run = Skein(root).run("flows/answer-tickets.skein", inputs)
    assert run.status == "passed", run.explain()
    outbox = (root / ".runs/outbox.jsonl").read_text().splitlines()
    kinds = sorted(json.loads(line)["kind"] for line in outbox)
    assert kinds == ["issue", "mail", "mail", "message"]
    names = [
        json.loads(line).get("locator") or ""
        for line in (root / f".runs/{run.id}/journal.jsonl").read_text().splitlines()
    ]
    assert len([name for name in names if name.startswith(f"{OURS}{run.id}.")]) == 2
