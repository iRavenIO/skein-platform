# scripts/

Tools for people who work on this repository. They are part of no package.

| File | What it is |
|---|---|
| [new.py](new.py) | makes a package of kind `executor`, `store`, `tracer` or `trigger` from [templates/](../templates/README.md) |
| [readme.py](readme.py) | runs the flow at the top of a README and writes its output into the page |

## new.py

```console
uv run python scripts/new.py store gcs     # packages/stores-gcs, docs/stores-gcs.md
uv run python scripts/new.py               # the usage text, exit status 2
```

It writes in `packages/` and `docs/` and adds two lines to `pyproject.toml`. The wiki page comes from `skein docs`, not from this script ([CONTRIBUTING.md](../CONTRIBUTING.md), step 7). It overwrites nothing: when the folder or the document exists, it stops with status 1 and changes nothing.

## readme.py

```console
uv run python scripts/readme.py                      # every page that begins with a flow
uv run python scripts/readme.py packages/stores-s3   # one page; `.` is the README of the repository
```

Use it when a package or the core writes something else than before. It changes only the output, and only when more than the id of the run and the seconds differ. What a package talks to is the stand-in of its own tests, so it needs no network and no Docker. The function `place_of` says which page needs which stand-in.

## Test it

```console
uv run pytest tests/test_new_package.py tests/test_readmes.py -q
```
