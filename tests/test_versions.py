"""Every package is at its version and at interface 1, and asks for the first core and the first
driver that it works with."""

from __future__ import annotations

import importlib
import tomllib
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "0.1.6"
VERSIONS = {
    "executors-docker": "0.1.3",
    "stores-s3": "0.1.4",
    "tracing-otlp": "0.1.3",
}
# What a package needs of Skein. `skein-drivers-s3` 0.1.0 is built for interface 0, which the core
# refuses. The tracer uses `SpansLost`, which the core has since 0.9.1.
NEEDS = {
    "executors-docker": {"skein-core>=0.9,<2"},
    "stores-s3": {"skein-core>=0.9,<2", "skein-drivers-s3>=0.1.1"},
    "tracing-otlp": {"skein-core>=0.9.1,<2"},
}


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _locked() -> dict[str, str]:
    return {item["name"]: item["version"] for item in _toml(ROOT / "uv.lock")["package"]}


def test_every_package_is_listed_here() -> None:
    folders = {path.parent.name for path in (ROOT / "packages").glob("*/pyproject.toml")}
    assert folders == set(VERSIONS) == set(NEEDS)


def test_the_version_of_the_repository() -> None:
    assert _toml(ROOT / "pyproject.toml")["project"]["version"] == REPOSITORY
    assert _locked()["skein-platform-workspace"] == REPOSITORY
    assert f"\n## {REPOSITORY}\n" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("folder", list(VERSIONS))
def test_the_version_and_the_interface_of_a_package(folder: str) -> None:
    project = _toml(ROOT / "packages" / folder / "pyproject.toml")["project"]
    module = importlib.import_module("skein_" + folder.replace("-", "_"))
    assert project["version"] == module.__version__ == VERSIONS[folder]
    assert _locked()[project["name"]] == VERSIONS[folder]
    assert module.SKEIN_INTERFACE == 1


@pytest.mark.parametrize("folder", list(NEEDS))
def test_what_a_package_needs_of_skein(folder: str) -> None:
    project = _toml(ROOT / "packages" / folder / "pyproject.toml")["project"]
    assert {need for need in project["dependencies"] if need.startswith("skein")} == NEEDS[folder]


def test_the_lock_file_has_the_drivers_for_interface_1() -> None:
    locked = {
        name: tuple(int(part) for part in version.split(".")[:3])
        for name, version in _locked().items()
        if name in ("skein-core", "skein-drivers-s3", "skein-drivers-files")
    }
    assert locked["skein-core"] >= (0, 9, 2)
    assert locked["skein-drivers-s3"] >= (0, 1, 1)
    assert locked["skein-drivers-files"] >= (0, 3, 1)
