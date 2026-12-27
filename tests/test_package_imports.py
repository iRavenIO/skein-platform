"""A package imports no other package of this repository."""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = re.compile(r"skein_(executors|stores|tracing|triggers)_\w+")


def foreign_imports(source: Path) -> list[str]:
    """Imports of platform packages other than those in the folder `source` itself."""
    own = {folder.name for folder in source.iterdir()}
    found = []
    for path in sorted(source.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            else:
                continue
            for name in names:
                top = name.split(".")[0]
                if PLATFORM.fullmatch(top) and top not in own:
                    found.append(f"{path.relative_to(source)}:{node.lineno} {top}")
    return found


def test_no_package_imports_another_one() -> None:
    sources = [*ROOT.glob("packages/*/src"), *ROOT.glob("templates/*/src")]
    assert len(sources) >= 4
    assert [item for source in sources for item in foreign_imports(source)] == []


def test_the_checker_finds_a_foreign_import(tmp_path: Path) -> None:
    package = tmp_path / "skein_stores_one"
    package.mkdir()
    (package / "__init__.py").write_text(
        "import skein\nfrom skein_stores_one import a\nfrom skein_executors_two.b import c\n"
    )
    assert foreign_imports(tmp_path) == ["skein_stores_one/__init__.py:3 skein_executors_two"]
