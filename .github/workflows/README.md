# .github/workflows/

| File | What it is |
|---|---|
| [ci.yml](ci.yml) | `uv sync --all-extras --frozen` and `make check`, on Python 3.11 and 3.12 |

It runs only when someone starts it on the Actions page (`workflow_dispatch`); [tests/test_workflow.py](../../tests/test_workflow.py) keeps it so. The gate is `make check` on your machine.

Not finished: it has never run. The core and Drivers are private repositories, so the install step needs a token that can read them, and none is configured.
