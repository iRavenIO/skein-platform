# `example`, a tracer

A tracer of Skein: it sends the spans of a run to a backend. The package is `skein-tracing-example`.

Each span becomes one line of JSON in the file `path`. Replace `export`.

## Settings

```toml
# skein.toml
[tracing]
use = "example"
path = "spans.jsonl"
```

A setting is a field of `Config` in the class. A secret is declared with `setting(secret=True, …)`; its value comes only from the environment.

## What it does

| Name | Meaning |
|---|---|
| `export` | gets a batch of finished spans and the tracer's settings |

The shapes are the contract "Tracers" of the plan for 0.7.0; the core describes them in its docs [17](https://github.com/iRavenIO/Skein/blob/main/docs/17-settings-and-services.md).

## Rules

- The core has masked the attributes. Add nothing that it has not seen.
- Raise when a batch cannot be sent. The core's exporter tries again; the tracer does not.
