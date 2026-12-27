"""The README of the repository, of each package and of each template.

They have one order: the logo, the name, one sentence, the smallest flow, its output, the rest. The
flow runs here with the settings of the page, and the output on the page is the real one. What a
package talks to is the stand-in of its own tests: no network, no Docker."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest
import readme
from readme import PAGES, ROOT, Place, Readme, absolute_path, logo, place_of, read, same, way_up


def page_of(page: str) -> Readme:
    return read((ROOT / page).read_text(encoding="utf-8"), way_up(page))


@pytest.mark.parametrize("page", PAGES)
def test_the_order_of_a_readme(page: str) -> None:
    found = page_of(page)
    assert found.sentence.endswith("."), "one sentence"
    assert not re.search(r"[.!?:] ", found.sentence), "one sentence"
    assert found.flow.startswith("FLOW: ")
    assert found.output.startswith("$ ")
    if page != "README.md":
        project = tomllib.loads((ROOT / page).with_name("pyproject.toml").read_text())["project"]
        assert found.name == project["name"]


HEADINGS = [
    "The files of this flow",
    "Install",
    "Settings",
    "What it does",
    "Limits",
    "Faults",
    "What is here",
    "Test it",
    "Documents",
]


@pytest.mark.parametrize("page", PAGES)
def test_the_headings_of_a_readme(page: str) -> None:
    text = (ROOT / page).read_text(encoding="utf-8")
    found = re.findall(r"^## (.+)$", text, re.M)
    assert found[0] == HEADINGS[0]
    if page != "README.md":
        assert found == HEADINGS


@pytest.mark.parametrize("page", [page for page in PAGES if page.startswith("packages/")])
def test_a_package_page_installs_from_pypi(page: str) -> None:
    name = page_of(page).name
    text = (ROOT / page).read_text(encoding="utf-8")
    assert f"uv add {name}\n" in text and f"pip install {name}`" in text
    assert not re.search(r"\]\((?!https://)", text), "PyPI finds a link only by a full address"


@pytest.fixture
def place(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Place]:
    with place_of(request.param, tmp_path) as place:
        yield place


@pytest.mark.parametrize(("page", "place"), [(p, p) for p in PAGES], indirect=["place"])
def test_the_output_of_a_readme_is_real(page: str, place: Place) -> None:
    found = page_of(page)
    assert same(place.play(found)) == same(found.output)


def test_the_flow_of_the_trigger_template_is_right(tmp_path: Path) -> None:
    """Its page shows `skein lint`, which does not read the flow."""
    place = Place(tmp_path)
    root = place.project("one", page_of("templates/trigger/README.md"))
    done = subprocess.run(
        ["skein", "check", "flows/greet.skein"],
        cwd=root,
        env=place.env,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize(
    ("old", "new", "fault"),
    [
        ("<picture>", "# hello\n<picture>", "logo"),
        (logo(way_up("templates/tracer/README.md")), logo(""), "logo"),
        ("```text", "Its output:\n\n```text", "after the logo"),
    ],
)
def test_a_readme_out_of_order_is_refused(old: str, new: str, fault: str) -> None:
    text = (ROOT / "templates/tracer/README.md").read_text(encoding="utf-8")
    up = way_up("templates/tracer/README.md")
    read(text, up)
    with pytest.raises(ValueError, match=fault):
        read(text.replace(old, new, 1), up)


def test_the_output_is_that_of_a_terminal() -> None:
    """A person sees the state first, and no line says it twice."""
    text = (ROOT / "templates/tracer/README.md").read_text(encoding="utf-8")
    output = read(text, way_up("templates/tracer/README.md")).output
    assert "\nok       line 3  " in output and "Run passed (exit status 0)" not in output
    assert "\x1b" not in output and "\r" not in output


def test_a_command_with_no_end_is_ended_with_its_children(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(readme, "COMMAND_S", 1.0, raising=False)
    command = ["/bin/sh", "-c", "sleep 30 & echo $! > child; wait"]
    with pytest.raises(ValueError, match="no end after 1 s"):
        readme.terminal(command, tmp_path, dict(os.environ))
    child = int((tmp_path / "child").read_text())
    end = time.monotonic() + 5
    while time.monotonic() < end:
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    os.kill(child, 9)
    pytest.fail("the child lives on")


def test_the_date_of_a_run_is_another_one_each_time() -> None:
    row = "run 20261225-054458-0791, {}\n"
    assert same(row.format("25 December, 05:44")) == same(row.format("3 May, 17:01"))
    assert same("took 25 December") != same("took 3 May")


def test_a_long_run_is_written_without_a_decimal() -> None:
    for row in ("ok       line 3  name{}\n", "passed   1 line in{}\n"):
        assert same(row.format("      0.4 s")) == same(row.format("       13 s"))
        assert same(row.format("      0.4 s")) == same(row.format("  1 min 5 s"))
    assert same("         waits 30 s\n") != same("         waits 40 s\n")


def test_no_page_shows_the_folders_that_stand_for_two_machines() -> None:
    assert not [page for page in PAGES if "../one/" in (ROOT / page).read_text(encoding="utf-8")]


def test_no_page_names_a_bucket_that_somebody_may_have() -> None:
    pages = [p for p in ROOT.rglob("*.md") if not {".venv", "tasks"} & set(p.parts)]
    assert not [p for p in pages if "s3://skein-runs" in p.read_text(encoding="utf-8")]


def test_an_old_output_is_written_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    page = "templates/tracer/README.md"
    shutil.copytree(ROOT / "templates" / "tracer", tmp_path / "templates" / "tracer")
    monkeypatch.setattr(readme, "ROOT", tmp_path)
    copy = tmp_path / page
    text = copy.read_text(encoding="utf-8")
    assert not readme.write_again(page), "a page that is right is not touched"
    assert copy.read_text(encoding="utf-8") == text

    copy.write_text(text.replace("passed   ", "went well", 1), encoding="utf-8")
    assert readme.write_again(page)
    assert same(copy.read_text(encoding="utf-8")) == same(text)


def test_a_folder_without_such_a_page_is_refused() -> None:
    command = [sys.executable, "scripts/readme.py", "docs"]
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "")
    assert "docs/README.md" in done.stderr


@pytest.mark.parametrize(
    ("shown", "refused"),
    [
        ("         /home/ada/project/\n         data/help/a.md\n", True),
        ("         saved /private/var/folders/z4/T/tmp1/a.md\n", True),
        ("folder: /tmp/hello/.runs\n", True),
        ("         data/help/a.md and ../tmp/a.md\n", False),
        ("         https://example.com/home/a\n", False),
    ],
)
def test_an_output_with_an_absolute_path_is_refused(shown: str, refused: bool) -> None:
    assert bool(absolute_path(shown)) is refused
