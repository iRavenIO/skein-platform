# packages/

The packages that the owner of a platform installs. Each folder is a Python package of its own, with its own version.

| Package | What it is |
|---|---|
| [executors-docker/](executors-docker/README.md) | runs each job as a container of Docker or Podman |
| [stores-s3/](stores-s3/README.md) | keeps the runs in an S3 bucket |
| [tracing-otlp/](tracing-otlp/README.md) | sends the spans of a run to an OpenTelemetry backend |

A package for Kubernetes is postponed.

Every folder has the same shape: `src/` (the code), `tests/`, `pyproject.toml` and a `README.md`. Its document is `docs/<folder>.md`. The names and the rules are in [docs/layout.md](../docs/layout.md).

To add one:

```console
uv run python scripts/new.py store gcs
```

[CONTRIBUTING.md](../CONTRIBUTING.md) has all steps.
