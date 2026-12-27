"""The look of the pages: the logo is the one of the design, and nothing else has a colour
(PL3.1, PL4.1).

The rules are in the workspace, in docs/design-use.md. A page has no picture but the logo. A
diagram is Mermaid, with the class lines below and no other colour."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

import pytest
from readme import logo

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT.parent / "design" / "iraven" / "logo"
RULES = ROOT.parent / "docs" / "design-use.md"
LOGOS = {
    "docs/logo/skein-ink.svg": "6302ff295dc537a161a6198c22f0027fcbbaf45666ce5cbd3a788e5410e3f644",
    "docs/logo/skein-white.svg": "9738800e6fee06120d1aadff1bdc89f7635964e6c5f6879139b79d5260f8e41e",
}
# The only place for a colour value. A line counts only as a whole.
CLASS_TEXT = """
classDef main fill:#FF8A5C,stroke:#C4481A,color:#0C2029,stroke-width:2px
classDef part stroke:#137D75,stroke-width:2px
"""
CLASS_LINES = CLASS_TEXT.strip().splitlines()
CLASSES = {line.split()[1] for line in CLASS_LINES}

PICTURES = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".ico", ".pdf"}
FONTS = {".woff", ".woff2", ".ttf", ".otf", ".eot"}
COLOUR = re.compile(
    r"(?<![\w&/])(?<!\]\()#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b|\b(?:rgb|hsl)a?\(", re.I
)
CODE = re.compile(r"^[ \t]*```.*?^[ \t]*```|`[^`\n]+`", re.M | re.S)  # shown as text, not drawn
MERMAID = re.compile(r"^[ \t]*```mermaid[ \t]*\n(.*?)^[ \t]*```", re.M | re.S)


def without_class_lines(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if line.strip() not in CLASS_LINES)


def problems_of_a_diagram(text: str) -> list[str]:
    rest = without_class_lines(text)
    found = [
        f"diagram: {word}"
        for word in ("%%{", "theme", "linkStyle", "classDef", "fill:", "stroke:", "color:")
        if word in rest
    ]
    if re.search(r"^\s*style\s", rest, re.M):
        found.append("diagram: style")
    defined = {line.split()[1] for line in text.splitlines() if line.strip() in CLASS_LINES}
    used = re.findall(r":::(\w+)", rest)
    for nodes, name in re.findall(r"^\s*class\s+(\S+)\s+(\w+)", rest, re.M):
        used += [name] * len(nodes.split(","))
    found += [f"diagram: class {name} has no class line" for name in {*used} - defined]
    if used.count("main") > 1:
        found.append("diagram: more than one node is `main`")
    return found


def problems_of_a_page(text: str) -> list[str]:
    diagrams = MERMAID.findall(text)
    text = CODE.sub("", text)
    for up in ("", "../../"):
        text = text.replace(logo(up), "")
    found = [
        f"page: {word}"
        for word in ("<img", "<picture", "<source", "<svg", "![")
        if word in text.lower()
    ]
    if re.search(r"<[a-z][^>]*\b(?:style|color|bgcolor)\s*=", text, re.I):
        found.append("page: a colour or a style in HTML")
    for diagram in diagrams:
        found += problems_of_a_diagram(diagram)
    return found


def problems_of_a_file(name: str, text: str) -> list[str]:
    found = [f"colour {value}" for value in COLOUR.findall(without_class_lines(text))]
    return found + (problems_of_a_page(text) if name.endswith(".md") else [])


def files() -> list[str]:
    """Every file of the repository, also one that is not committed yet."""
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    shown = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return sorted(name for name in {*shown.split("\0")} if name and (ROOT / name).is_file())


@pytest.mark.parametrize("name", list(LOGOS))
def test_the_logo_is_the_one_of_the_design(name: str) -> None:
    data = (ROOT / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == LOGOS[name]
    if DESIGN.is_dir():  # the workspace is beside this repository
        assert data == (DESIGN / Path(name).name).read_bytes()


def test_the_class_lines_are_those_of_the_design() -> None:
    assert {"main", "part"} == CLASSES
    if RULES.is_file():  # the workspace is beside this repository
        section = RULES.read_text(encoding="utf-8").partition("\n## Diagrams\n")[2]
        block = section.partition("```\n")[2].partition("```")[0]
        assert block.splitlines() == CLASS_LINES


def test_there_is_no_other_picture_and_no_font() -> None:
    found = {name for name in files() if Path(name).suffix.lower() in PICTURES | FONTS}
    assert found == set(LOGOS)


def test_no_page_and_no_source_breaks_a_rule() -> None:
    names = [name for name in files() if name not in LOGOS and name != "uv.lock"]
    assert "README.md" in names and "wiki/Home.md" in names
    found = {
        name: problems
        for name in names
        if (problems := problems_of_a_file(name, (ROOT / name).read_text(encoding="utf-8")))
    }
    assert found == {}


def writes_past_the_look(source: str) -> list[str]:
    """What a source may not have: only `skein.look` knows a terminal and its colours."""
    return re.findall(r"isatty|\bprint\(|sys\.std(?:out|err)|\\x1b|\\033|\\e\[|\x1b", source, re.I)


def test_only_the_look_of_the_core_writes_for_a_person() -> None:
    sources = [name for name in files() if re.match(r"scripts/|\w+/[\w-]+/src/", name)]
    sources = [name for name in sources if name.endswith(".py")]
    assert "scripts/new.py" in sources and "templates/store/src/skein_stores_example/store.py" in (
        sources
    )
    found = {
        name: writes_past_the_look((ROOT / name).read_text(encoding="utf-8")) for name in sources
    }
    assert {name: words for name, words in found.items() if words} == {}


@pytest.mark.parametrize(
    "source", ['print("ok")', "sys.stdout.write(x)", "if out.isatty():", r'"\x1b[32mok"', "\x1b[2m"]
)
def test_a_source_that_writes_past_the_look_is_found(source: str) -> None:
    assert writes_past_the_look(source)


HEX = "#" + "12ab34"  # not written as one, because this file is checked too


@pytest.mark.parametrize(
    "text",
    [
        f"The ground is {HEX}.",
        "The ground is " + "rgb" + "(1, 2, 3).",
        f"classDef main fill:{HEX}",
        CLASS_LINES[0] + ",opacity:1",
        "![A badge](https://img.shields.io/x)",
        '<img src="docs/logo/skein-ink.svg" alt="Skein">',
        logo("").replace("168", "300"),
        '<p style="margin: 0">text</p>',
        "```mermaid\nflowchart LR\n  a --> b\n  style a fill:red\n```\n",
        "```mermaid\n%%{init: {}}%%\nflowchart LR\n  a --> b\n```\n",
        "```mermaid\nflowchart LR\n  a:::part --> b\n```\n",
        f"```mermaid\nflowchart LR\n  a:::files --> b\n  {CLASS_LINES[1]}\n```\n",
        f"```mermaid\nflowchart LR\n  a:::good --> b\n  classDef good stroke:{HEX}\n```\n",
        f"```mermaid\nflowchart LR\n  a:::main --> b:::main\n  {CLASS_LINES[0]}\n```\n",
        f"```mermaid\nflowchart LR\n  a --> b\n  class a,b main\n  {CLASS_LINES[0]}\n```\n",
    ],
)
def test_a_page_that_breaks_a_rule_is_found(text: str) -> None:
    assert problems_of_a_file("page.md", text)


def test_a_page_that_keeps_the_rules_passes() -> None:
    lines = "\n  ".join(CLASS_LINES)
    diagram = f"```mermaid\nflowchart LR\n  a:::main --> b:::part --> c\n  {lines}\n```\n"
    page = f"{logo('')}\n# Skein\n\n[Add](#add) one, as in #12, without an `<img>`.\n\n{diagram}"
    assert problems_of_a_file("page.md", page) == []
