# Repository layout, packaging and checks

One repository, one package per folder. Each package is installed and versioned on its own; they share tooling.

| Path | What it is |
|---|---|
| `pyproject.toml` | the root of the uv workspace, not a package: development tools, sources, ruff, mypy, pytest |
| `uv.lock` | the exact version of every dependency |
| `Makefile` | `make check`, `make fmt` |
| `CONTRIBUTING.md` | how to add a package |
| `.github/workflows/ci.yml` | the same checks, started by hand only |
| `packages/` | the packages: `executors-docker/`, `stores-s3/`, `tracing-otlp/` |
| `templates/` | one small package that works for each kind: `executor/`, `store/`, `tracer/`, `trigger/` |
| `scripts/new.py` | makes a package: `uv run python scripts/new.py <kind> <name>` |
| `scripts/readme.py` | writes the output of the flow at the top of a README into the page |
| `tests/` | checks of the whole repository |
| `docs/` | this file, the decisions, one document for each package, the logo |
| `wiki/` | written by `skein docs`: `Home.md` and one page for each package; the `*.extra.md` files are written by hand |

## Names

| Kind | Folder and document | Distribution | Module | Entry point group |
|---|---|---|---|---|
| `executor` | `executors-<name>` | `skein-executors-<name>` | `skein_executors_<name>` | `skein.executors` |
| `store` | `stores-<name>` | `skein-stores-<name>` | `skein_stores_<name>` | `skein.stores` |
| `tracer` | `tracing-<name>` | `skein-tracing-<name>` | `skein_tracing_<name>` | `skein.tracers` |
| `trigger` | `triggers-<name>` | `skein-triggers-<name>` | `skein_triggers_<name>` | `skein.triggers` |

`<name>` is also the name of the entry point: the type of an executor, the scheme of a store, the name of a tracer or of a trigger writer. A package may register in a second group: `skein-executors-kubernetes`, which is postponed, would also hold the trigger writer `kubernetes-cronjob`.

## Where dependencies come from

The core and the packages of Drivers come from GitHub:

```toml
# pyproject.toml (workspace root)
[tool.uv.sources]
skein = { git = "https://github.com/iRavenIO/Skein", branch = "main" }
skein-drivers-s3 = { git = "https://github.com/iRavenIO/skein-drivers", branch = "main", subdirectory = "packages/s3" }
```

`uv.lock` pins the commits. `skein-stores-s3` depends on `skein-drivers-s3`. uv finds `skein-drivers-files`, which it depends on, through the workspace of Drivers.

No source may be a path outside this repository. uv reads these sources when a project installs a package straight from GitHub (`uv add "skein-stores-s3 @ git+https://github.com/iRavenIO/skein-platform#subdirectory=packages/stores-s3"`), and in that clone `../Core` does not exist (`tests/test_install_sources.py`).

- To build on a newer `main` of the core or of Drivers: `uv lock --upgrade-package skein`, then `uv sync --all-extras`, then `uv run python scripts/readme.py`, which makes the outputs in the README files again.
- Lock against public PyPI only: `UV_INDEX_URL=https://pypi.org/simple uv lock` (`tests/test_lock_file.py`).

## Rules

- A package imports the core, its own dependencies and, where the design says so, one package of Drivers. It imports no other package of this repository (`tests/test_package_imports.py`).
- Names from the plan's contracts are used exactly as written.
- Every package is built for interface 1 of the core: `SKEIN_INTERFACE = 1`, and `skein-core>=0.9,<2` in its dependencies, or a higher lower limit when it uses something newer (`skein-tracing-otlp`: 0.9.1). A package of Drivers needs a lower limit too: its first version for interface 1 (`skein-drivers-s3`: 0.1.1). `tests/test_versions.py` holds the versions and the limits.
- `make check` uses no network, no Docker and no cluster. Each package has a fake of what it talks to and passes the core's contract suite against it.
- A test against a real service is marked `live`; a test on the cluster is marked `cluster`. Neither is part of `make check`.
- A secret is passed by name. Its value is never in an argument, a log, an error or a file.
- A new package starts from `scripts/new.py`.
- A page has no picture but the logo in `docs/logo/`, no badge and no colour value. A diagram is Mermaid, with the class lines in `tests/test_design.py`.
- The README of the repository, of a package and of a template begins with the logo, the name, one sentence, the smallest flow and its real output. After that a package and a template have the same headings in the same order (`tests/test_readmes.py`).
- A package writes nothing for a person: its errors go to the core. A script writes through `skein.look` of the core, never with an escape code of its own (`tests/test_design.py`).
- Python 3.11 or newer, typed, `mypy` strict for code and tests.

## `make check`

```console
uv run ruff check .
uv run ruff format --check .
uv run mypy scripts tests
MYPYPATH=<folder>/src uv run mypy <folder>/src <folder>/tests    # each package and each template
uv run pytest -q                                                 # packages, templates, tests
uv run skein lint <each package and each template>
uv run skein docs <each package> --out wiki/ --check
```

When a wiki page is out of date, write the pages again and commit them: `uv run skein docs packages/* --out wiki/`.

The templates are checked like packages. They are not workspace members and are never published.
