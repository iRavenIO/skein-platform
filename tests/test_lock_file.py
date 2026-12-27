"""uv.lock must point at public PyPI only, or at the public iRavenIO repositories."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

LOCK = Path(__file__).resolve().parents[1] / "uv.lock"
PUBLIC_INDEX = "https://pypi.org/simple"
PUBLIC_FILES = "https://files.pythonhosted.org/"
PUBLIC_GIT = "https://github.com/iRavenIO/"


def _packages() -> list[dict[str, Any]]:
    packages: list[dict[str, Any]] = tomllib.loads(LOCK.read_text(encoding="utf-8"))["package"]
    return packages


def _is_public(source: dict[str, Any]) -> bool:
    if "registry" in source:
        return str(source["registry"]) == PUBLIC_INDEX
    if "git" in source:
        return str(source["git"]).startswith(PUBLIC_GIT)
    return set(source) <= {"editable", "virtual", "directory"}


def test_every_registry_is_public_pypi() -> None:
    for package in _packages():
        assert _is_public(package["source"]), package["name"]


def test_every_file_comes_from_public_pypi() -> None:
    urls = 0
    for package in _packages():
        files = list(package.get("wheels", []))
        if "sdist" in package:
            files.append(package["sdist"])
        for item in files:
            urls += 1
            assert item["url"].startswith(PUBLIC_FILES), (package["name"], item["url"])
    assert urls > 0


def test_the_checker_rejects_a_private_mirror() -> None:
    assert not _is_public({"registry": "https://mirror.example/simple"})
    assert not _is_public({"git": "https://git.example/team/repository"})
    assert not _is_public({"url": "https://mirror.example/package.whl"})
