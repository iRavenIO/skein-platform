"""Create a new package from templates/<kind>.

    uv run python scripts/new.py <kind> <name>

<kind> is executor, store, tracer or trigger. <name> is what a project writes in its
configuration: lower case letters and digits, with single hyphens. For a store it is the
scheme of the URL. `store s3` creates:

    packages/stores-s3/     skein-stores-s3 with its entry point, a class S3Store and tests
    docs/stores-s3.md       its document

and adds the package to the workspace in pyproject.toml.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

from skein import look

ROOT = Path(__file__).resolve().parent.parent
# kind -> the first part of the folder, the document, the distribution and the module
FAMILIES = {
    "executor": "executors",
    "store": "stores",
    "tracer": "tracing",
    "trigger": "triggers",
}
MARK = "# packages of this repository; scripts/new.py adds a line here"


def add_to_workspace(text: str, distribution: str) -> str:
    """pyproject.toml with the package in the group `dev` and in the uv sources."""
    dev, sources = f"  {MARK}\n", f"\n{MARK}\n"
    if text.count(dev) != 1 or text.count(sources) != 1:
        raise ValueError(f"pyproject.toml must have the line {MARK!r} in dev and in the sources")
    text = text.replace(dev, f'  "{distribution}",\n{dev}')
    return text.replace(sources, f"\n{distribution} = {{ workspace = true }}{sources}")


def main(argv: list[str]) -> int:
    known = len(argv) == 3 and argv[1] in FAMILIES
    if not known or not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", argv[2]):
        look.err().write((__doc__ or "").rstrip())
        return 2
    kind, name = argv[1], argv[2]
    page = f"{FAMILIES[kind]}-{name}"
    target, document = ROOT / "packages" / page, ROOT / "docs" / f"{page}.md"
    for path in (target, document):
        if path.exists():
            look.failure(
                f"{path} exists already",
                "This script overwrites nothing.",
                "Choose another name, or remove what is there.",
            )
            return 1
    workspace = ROOT / "pyproject.toml"
    try:
        changed = add_to_workspace(workspace.read_text(encoding="utf-8"), f"skein-{page}")
    except ValueError as error:
        look.failure(
            str(error),
            "The new package is written above that line.",
            "Put the line back in both places, then run the command again.",
        )
        return 1

    def renamed(text: str) -> str:
        for old, new in (
            (f"templates/{kind}", f"packages/{page}"),
            ("_example", "_" + name.replace("-", "_")),
            ("Example", "".join(part.capitalize() for part in name.split("-"))),
            ("example", name),
        ):
            text = text.replace(old, new)
        return text

    template = ROOT / "templates" / kind
    shutil.copytree(template, target, ignore=shutil.ignore_patterns("__pycache__"))
    # the deepest first, so that a folder is renamed after what is in it
    for path in sorted(target.rglob("*"), reverse=True):
        if path.is_file():
            path.write_text(renamed(path.read_text(encoding="utf-8")), encoding="utf-8")
        path.rename(path.with_name(renamed(path.name)))
    (target / "doc.md").rename(document)
    workspace.write_text(changed, encoding="utf-8")
    look.say(
        "ok",
        f"created {target.relative_to(ROOT)} and {document.relative_to(ROOT)}",
        ["next: uv sync --all-extras, then CONTRIBUTING.md, step 2"],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
