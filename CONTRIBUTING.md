# Adding a package

A package here gives Skein a place to run jobs (`executor`), a place to keep runs (`store`), a backend for spans (`tracer`) or a platform to write triggers for (`trigger`). [docs/layout.md](docs/layout.md) has the rules for all of them.

1. **Create it** from the template of its kind. The name is what a project writes in its configuration; for a store it is the scheme of the URL.
   ```console
   uv run python scripts/new.py store gcs
   uv sync --all-extras
   ```
   This gives `packages/stores-gcs/` (`skein-stores-gcs`, its entry point, the class `GcsStore`, tests, READMEs) and `docs/stores-gcs.md`, and adds the package to the workspace in `pyproject.toml`. Its tests pass at once.
2. **Set what it depends on** in its `pyproject.toml`: keep `skein-core>=0.9,<2`, or raise the lower limit to the first core that has what you use, and add its own dependencies.
3. **Write a fake** of what it talks to: a server in memory, or a command that is a script. `make check` uses nothing else.
4. **Write the tests first**: the core's contract suite for the kind, run against the fake; every setting; every error, with a clear message; no secret in an argument, a log or an error.
5. **Write the code.** It has the methods of the core's interface, with exactly those names.
6. **Test it live** where that is possible: `tests/live/` in the package, marked `live`, skipped with a reason when the service is not there.
7. **Write `docs/<package>.md`**: settings, what it needs, limits, what was tried live. The README is also the page on PyPI, so its links are full addresses. It begins with the logo, the name, one sentence, the smallest flow and its real output; `scripts/readme.py` runs the flow against your fake and writes the output, so add the fake to `place_of` there. Keep its headings and their order: they are the same in every package. Bring the README of the package and the tables in [README.md](README.md) and [packages/README.md](packages/README.md) up to date. Then write its wiki page, and a short `wiki/<page>.extra.md` if the page needs an example:
   ```console
   uv run skein docs packages/* --out wiki/
   ```
8. **Check it**: `make check`. It is the gate; the workflow on GitHub runs only when someone starts it by hand.

A part that is missing in the core or in Drivers is asked for there. It is never copied or worked around here.

## What `make check` runs

| Check | Command |
|---|---|
| style | `ruff check`, `ruff format --check` |
| types | `mypy`, strict, for each package on its own, tests included |
| tests without network | `pytest`, without the marks `live` and `cluster` |
| the interface rules of the core | `skein lint` of each package and each template |
| wiki pages up to date | `skein docs` of each package, with `--check` |
