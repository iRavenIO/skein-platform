"""Run the flow at the top of a README, and write its output into the page.

    uv run python scripts/readme.py              every page that begins with a flow
    uv run python scripts/readme.py <folder>...  these: `packages/stores-s3`, or `.`

A page begins with the logo, the name, one sentence, the smallest flow, and its output. The flow
and the settings of the page go into an empty folder, and the commands of the output run there.
What a package talks to is the stand-in of its own tests: no network, no Docker.

`tests/test_readmes.py` does the same and compares."""

from __future__ import annotations

import fcntl
import importlib.util
import os
import re
import select
import shlex
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import tomllib
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from skein import look

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    "README.md",
    *(
        path.parent.relative_to(ROOT).as_posix() + "/README.md"
        for kind in ("packages", "templates")
        for path in sorted(ROOT.glob(f"{kind}/*/pyproject.toml"))
    ),
]
START = re.compile(
    r"# (?P<name>\S+)\n\n(?P<sentence>[^\n]+)\n\n"
    r"```skein\n(?P<flow>.*?)```\n\n```text\n(?P<output>.*?)```\n\n",
    re.S,
)
SETTINGS = re.compile(r"```toml\n(# skein\.toml\n.*?)```", re.S)
RUN = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")
DATE = re.compile(r"\b\d{1,2} [A-Z][a-z]+, \d\d:\d\d\b")  # when a run began
# How long a line or the run took, in the rows that start with a state: from 10 s on no decimal.
TOOK = re.compile(
    r"^((?:ok|passed|failed|waiting|paused|warning|skipped)\b.*?) +(?:\d+ min )?\d+(?:\.\d)? s$",
    re.M,
)
SECONDS = re.compile(r"\d+\.\d s")
COLUMNS = 80  # of the terminal that the commands run in
COMMAND_S = 300.0  # how long one command may take
HOME = "/tmp/hello"  # the folder of the project, on every page
RAW = "https://raw.githubusercontent.com/iRavenIO/skein-platform/main/"
ELSEWHERE = "# on another machine"  # a second folder with the same project and no runs


def logo(up: str) -> str:
    """The logo element of a page. `up` is what `way_up` gives."""
    return (
        "<picture>\n"
        '  <source media="(prefers-color-scheme: dark)" '
        f'srcset="{up}docs/logo/skein-white.svg">\n'
        f'  <img src="{up}docs/logo/skein-ink.svg" alt="Skein" width="168">\n'
        "</picture>\n"
    )


@dataclass(frozen=True)
class Readme:
    name: str
    sentence: str
    flow: str
    output: str
    settings: str  # those of the project, which come after the output; empty when there are none


def read(text: str, up: str) -> Readme:
    """The beginning of a page. A ValueError says which rule of the order it breaks."""
    if not text.startswith(logo(up) + "\n"):
        raise ValueError("the page does not begin with the logo")
    text = text.removeprefix(logo(up) + "\n")
    start = START.match(text)
    if start is None:
        raise ValueError("after the logo: the name, one sentence, the flow and its output")
    settings = SETTINGS.search(text, start.end())
    return Readme(**start.groupdict(), settings=settings.group(1) if settings else "")


def load(path: str) -> Any:
    """A module of the tests of a package. Their folders are no packages."""
    name = "readme_" + re.sub(r"\W", "_", path)
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def installed(template: Path, folder: Path) -> str:
    """What an installed template has: its code, and its entry point in the metadata."""
    project = tomllib.loads((template / "pyproject.toml").read_text())["project"]
    info = folder / f"{project['name'].replace('-', '_')}-{project['version']}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {project['name']}\nVersion: {project['version']}\n"
    )
    (info / "entry_points.txt").write_text(
        "".join(
            f"[{group}]\n" + "".join(f"{name} = {value}\n" for name, value in points.items())
            for group, points in project["entry-points"].items()
        )
    )
    return os.pathsep.join([str(template / "src"), str(folder)])


# A row of a line that runs, with what stands under it. A terminal that can move its cursor writes
# the result over it; a dumb one, which this is, leaves it there.
RUNNING = re.compile(r"^running .*\n(?: .*\n)*", re.M)


def screen(written: str) -> str:
    """What stands in the terminal at the end."""
    return RUNNING.sub("", written.replace("\r\n", "\n"))


# A path from the root. It differs between computers, and where a terminal wraps it, so no name
# can stand for it in an output.
ABSOLUTE = re.compile(r"(?<![\w.:/-])/(?:home|Users|private|var|tmp|opt|root)/")


def absolute_path(output: str) -> str | None:
    """The first line of an output that names a path from the root."""
    return next((line for line in output.splitlines() if ABSOLUTE.search(line)), None)


def terminal(command: list[str], cwd: Path, env: dict[str, str]) -> tuple[int, str]:
    """What a person sees: the command in a terminal of `COLUMNS` columns, without colours."""
    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, COLUMNS, 0, 0))
    # A CI, `uv run` or the caller's own width would change what is shown.
    hidden = (
        "CI",
        "GITHUB_ACTIONS",
        "GITLAB_CI",
        "UV_RUN_RECURSION_DEPTH",
        "COLUMNS",
        "FORCE_COLOR",
    )
    env = {name: value for name, value in env.items() if name not in hidden}
    env |= {"NO_COLOR": "1", "TERM": "dumb", "PYTHONIOENCODING": "utf-8"}
    shown = bytearray()
    end = time.monotonic() + COMMAND_S
    with subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=slave,
        stderr=slave,
        start_new_session=True,  # so that its children can be ended with it
    ) as process:
        os.close(slave)
        try:
            while True:
                if not select.select([master], [], [], max(0.0, end - time.monotonic()))[0]:
                    raise ValueError(f"no end after {COMMAND_S:g} s: {shlex.join(command)}")
                try:
                    block = os.read(master, 65536)
                except OSError:  # Linux says so when the last writer has gone
                    break
                if not block:
                    break
                shown += block
        except BaseException:  # no end in time, or this script was interrupted
            with suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
            raise
        finally:
            os.close(master)
    return process.returncode, screen(shown.decode("utf-8"))


class Place:
    """Where the flow of a page runs: the environment, and what stands for an address."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.instead: dict[str, str] = {}
        self.env = {name: v for name, v in os.environ.items() if not name.startswith("SKEIN_")}
        self.env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), "/usr/bin", "/bin"])

    def project(self, name: str, page: Readme) -> Path:
        root = (self.folder / name).resolve()
        (root / "flows").mkdir(parents=True)
        (root / "flows" / "greet.skein").write_text(page.flow, encoding="utf-8")
        settings = page.settings
        for shown, real in self.instead.items():
            assert shown in settings
            settings = settings.replace(shown, real)
        (root / "skein.toml").write_text(settings, encoding="utf-8")
        return root

    def play(self, page: Readme) -> str:
        """Run the commands of the output and give the output that they have now."""
        root = self.project("one", page)
        run, lines = "", []
        for line in page.output.splitlines():
            if line.startswith(ELSEWHERE):
                root = self.project("two", page)
                lines.append(line)
            if not line.startswith("$ "):
                continue
            command = RUN.sub(run, line.removeprefix("$ "))
            here = ROOT if command.startswith("skein lint") else root
            code, output = terminal(["/bin/sh", "-c", command], here, self.env)
            assert code == 0, output
            if new := RUN.search(output):
                run = new.group()
            lines += [f"$ {command}", *output.splitlines()]
        # both folders have one name on a page: each is the folder of the project on its machine
        folders = re.escape(str(self.folder.resolve())) + "/(one|two)"
        # seen from the other folder, a file of the first one has a way through `..`
        shown = re.sub(r"\.\./(one|two)/", "", "\n".join(lines))
        output = re.sub(folders, HOME, shown) + "\n"
        assert not (named := absolute_path(output)), f"an absolute path in an output: {named}"
        return output


@contextmanager
def place_of(page: str, folder: Path) -> Iterator[Place]:
    """The place for the flow of a page, with the stand-in that its package needs."""
    place = Place(folder)
    end: Callable[[], object] = tuple
    if page in ("README.md", "packages/executors-docker/README.md"):
        docker = load("packages/executors-docker/tests/conftest.py").FakeDocker(folder / "docker")
        docker.images({"my-project:1": {}})
        place.env["FAKE_DOCKER_STATE"] = str(docker.state)
        place.env["PATH"] = f"{folder / 'docker'}{os.pathsep}{place.env['PATH']}"
        end = docker.close
    elif page == "packages/stores-s3/README.md":
        module = load("packages/stores-s3/tests/conftest.py")
        s3 = module.FakeS3()
        s3.client().create_bucket(Bucket="skein-runs")
        place.instead["<your-bucket>"] = "skein-runs"  # the reader puts their own name
        for name in ("endpoint_url", "region", "addressing_style", *module.KEYS):
            place.env[f"SKEIN_DRIVERS__STORAGE__{name.upper()}"] = s3.settings[name]
        end = s3.server.shutdown
    elif page == "packages/tracing-otlp/README.md":
        receiver = load("packages/tracing-otlp/tests/conftest.py").Receiver()
        place.instead["http://localhost:4318"] = receiver.url
        end = receiver.close
    else:
        place.env["PYTHONPATH"] = installed((ROOT / page).parent, folder / "site")
        if page.startswith("templates/store/"):
            place.instead["/srv/skein"] = str(folder / "kept")
    try:
        yield place
    finally:
        end()


def same(text: str) -> str:
    """Without what each run changes: its id, its date, the seconds and their column."""
    text = DATE.sub("<date>", RUN.sub("<run>", text))
    text = TOOK.sub(r"\1 0.0 s", text)
    return re.sub(" +", " ", SECONDS.sub("0.0 s", text))


def way_up(page: str) -> str:
    """What stands before a path from the root. The page of a package is also its page on PyPI,
    which finds a picture only by a full address."""
    return RAW if "/" in page else ""


def write_again(page: str) -> bool:
    """Put the output of now into a page. False when it says the same already."""
    path = ROOT / page
    text = path.read_text(encoding="utf-8")
    found = read(text, way_up(page))
    with tempfile.TemporaryDirectory() as folder, place_of(page, Path(folder)) as place:
        output = place.play(found)
    if same(output) == same(found.output):
        return False
    path.write_text(text.replace(f"```text\n{found.output}", f"```text\n{output}", 1), "utf-8")
    return True


def main(argv: list[str]) -> int:
    pages = [(Path(folder) / "README.md").as_posix() for folder in argv[1:]] or PAGES
    if unknown := [page for page in pages if page not in PAGES]:
        look.failure(
            f"no page that begins with a flow: {', '.join(unknown)}",
            "Only the README of the repository, of a package and of a template begins with one.",
            "Name its folder, such as packages/stores-s3, or name none for all of them.",
        )
        return 2
    for page in pages:
        look.say("ok", f"{page}: {'the output is new' if write_again(page) else 'up to date'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
