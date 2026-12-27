"""`scripts/new.py <kind> <name>` makes a package that passes its own tests (P0.1)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import NamedTuple

import pytest

ROOT = Path(__file__).resolve().parent.parent


class Case(NamedTuple):
    kind: str
    name: str
    page: str  # the folder in packages/, and the document in docs/
    group: str
    value: str


# Names that no package of this repository has: the tests copy the real pyproject.toml.
CASES = [
    Case(
        "executor",
        "acme",
        "executors-acme",
        "skein.executors",
        "skein_executors_acme:AcmeExecutor",
    ),
    Case("store", "acme", "stores-acme", "skein.stores", "skein_stores_acme:AcmeStore"),
    Case("tracer", "acme", "tracing-acme", "skein.tracers", "skein_tracing_acme:AcmeTracer"),
    Case(
        "trigger",
        "acme-ci",
        "triggers-acme-ci",
        "skein.triggers",
        "skein_triggers_acme_ci:AcmeCiTrigger",
    ),
]


def run(*command: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    """What scripts/new.py reads and writes, in a folder of its own."""
    root = tmp_path / "Platform"
    for name in ("scripts", "templates"):
        shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("packages", "docs"):
        (root / name).mkdir()
    shutil.copy(ROOT / "pyproject.toml", root)
    return root


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.kind)
def test_a_new_package(repository: Path, case: Case) -> None:
    made = run(sys.executable, "scripts/new.py", case.kind, case.name, cwd=repository)
    assert made.returncode == 0, made.stderr
    package = repository / "packages" / case.page
    module = case.value.split(":")[0]
    distribution = f"skein-{case.page}"

    project = tomllib.loads((package / "pyproject.toml").read_text())["project"]
    assert project["name"] == distribution
    assert project["entry-points"] == {case.group: {case.name: case.value}}
    assert (package / "src" / module / "py.typed").is_file()
    assert (package / "tests" / f"test_{case.name.replace('-', '_')}.py").is_file()
    assert (repository / "docs" / f"{case.page}.md").is_file()

    # nothing of the template is left
    for path in [*package.rglob("*"), repository / "docs" / f"{case.page}.md"]:
        assert "example" not in path.name.lower(), path
        if path.is_file():
            assert "example" not in path.read_text(encoding="utf-8").lower(), path

    # the workspace knows the package
    workspace = tomllib.loads((repository / "pyproject.toml").read_text())
    assert distribution in workspace["dependency-groups"]["dev"]
    assert workspace["tool"]["uv"]["sources"][distribution] == {"workspace": True}

    # it is not installed here: its sources go on the import path of its own tests
    tested = run(
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--import-mode=importlib",
        "--rootdir",
        str(package),
        "-o",
        f"pythonpath={package / 'src'}",
        str(package / "tests"),
        cwd=package,
    )
    assert tested.returncode == 0, tested.stdout + tested.stderr


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.kind)
def test_lint_of_a_new_package(repository: Path, case: Case) -> None:
    made = run(sys.executable, "scripts/new.py", case.kind, case.name, cwd=repository)
    assert made.returncode == 0, made.stderr
    skein = Path(sys.executable).parent / "skein"
    linted = run(str(skein), "lint", "--json", f"packages/{case.page}", cwd=repository)
    assert json.loads(linted.stdout)[0]["problems"] == []
    assert linted.returncode == 0


def test_make_check_lints_the_packages_and_the_templates() -> None:
    shown = run("make", "-n", "check", cwd=ROOT).stdout
    (line,) = [line for line in shown.splitlines() if "skein lint" in line]
    folders = [
        path.parent.relative_to(ROOT).as_posix()
        for kind in ("packages", "templates")
        for path in sorted(ROOT.glob(f"{kind}/*/pyproject.toml"))
    ]
    assert len(folders) >= 4 and set(folders) == set(line.split("skein lint")[1].split())


def test_make_check_compares_the_wiki_with_the_packages() -> None:
    shown = run("make", "-n", "check", cwd=ROOT).stdout
    (line,) = [line for line in shown.splitlines() if "skein docs" in line]
    packages = {path.parent.name for path in ROOT.glob("packages/*/pyproject.toml")}
    words = line.split("skein docs")[1].split()
    assert {word for word in words if word.startswith("packages/")} == {
        f"packages/{name}" for name in packages
    }
    assert "--check" in words and words[words.index("--out") + 1].rstrip("/") == "wiki"


def test_wrong_arguments_change_nothing(repository: Path) -> None:
    before = (repository / "pyproject.toml").read_text()
    for arguments in (["store"], ["driver", "acme"], ["store", "Bad_Name"], ["store", "../x"]):
        assert run(sys.executable, "scripts/new.py", *arguments, cwd=repository).returncode == 2
    assert list((repository / "packages").iterdir()) == []
    assert (repository / "pyproject.toml").read_text() == before


def test_an_existing_package_is_not_overwritten(repository: Path) -> None:
    first = run(sys.executable, "scripts/new.py", "store", "acme", cwd=repository)
    assert first.returncode == 0, first.stderr
    before = (repository / "pyproject.toml").read_text()
    again = run(sys.executable, "scripts/new.py", "store", "acme", cwd=repository)
    assert again.returncode == 1
    assert "exists already" in again.stderr
    assert again.stdout == "" and len(again.stderr.splitlines()) == 3, "what, why, what to do"
    assert (repository / "pyproject.toml").read_text() == before


def test_a_workspace_without_the_marked_line_is_not_changed(repository: Path) -> None:
    workspace = repository / "pyproject.toml"
    before = workspace.read_text().replace("scripts/new.py adds a line here", "")
    workspace.write_text(before)
    made = run(sys.executable, "scripts/new.py", "store", "acme", cwd=repository)
    assert made.returncode == 1
    assert "must have the line" in made.stderr and len(made.stderr.splitlines()) == 3
    assert list((repository / "packages").iterdir()) == []
    assert workspace.read_text() == before
