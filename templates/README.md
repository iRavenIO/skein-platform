# templates/

The packages that new packages start from: one for each kind, small, and working.

| Template | What it does as it is |
|---|---|
| [executor/](executor/README.md) | runs each job as a process on this machine |
| [store/](store/README.md) | keeps the objects of a run as files in a folder |
| [tracer/](tracer/README.md) | appends each span to a file |
| [trigger/](trigger/README.md) | accepts no start line and writes nothing |

`scripts/new.py` copies one to `packages/`, moves its `doc.md` to `docs/`, and puts the new name wherever the template says `example`:

```console
uv run python scripts/new.py executor docker
```

## Rules

- The word `example`, in any form, stands for the name of the new package. Do not use it for anything else inside a template.
- The README of a template begins like that of every package: the logo, the name, one sentence, a flow, its output. When the output changes, `scripts/readme.py` writes it again.
- The links in a template's README are those of a copy, so in the template they lead nowhere. They are full addresses, because the README of a package is its page on PyPI.
- A template is not a member of the workspace and is never published.

## Test

`make check` tests, type-checks and lints the templates like packages. `executor/`, `store/` and `tracer/` pass the core's contract suites (`executor_contract`, `store_contract`, `tracer_contract`), and so does every package made from them. `trigger/` accepts no line, so its suite, `trigger_contract`, comes with the first line that a new package accepts. `tests/test_new_package.py` checks the copies.

```console
uv run pytest templates tests/test_new_package.py tests/test_readmes.py -q
```
