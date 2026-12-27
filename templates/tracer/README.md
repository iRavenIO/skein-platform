<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/logo/skein-white.svg">
  <img src="../../docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-tracing-example

A tracer of Skein that sends the spans of a run to a backend.

```skein
FLOW: Greet Ada

  WHEN pick {input.name}
    AS [name]
  RETURN {name.value}
```

```text
$ skein run flows/greet.skein --input name=Ada
flows/greet.skein  1 line

ok       line 3  pick {input.name}                                         0.2 s

passed   1 line in 0.2 s
         returned value: "Ada"
         see it with: skein show 20261225-054504-0d18
$ grep -c span_id spans.jsonl
4
```

## The files of this flow

The flow does not name the tracer. The settings of the project name the file that gets the spans:

```toml
# skein.toml
[tracing]
use = "example"
path = "spans.jsonl"
```

The four spans are the run, its branch, the line and the attempt.

## Install

The package is needed where the engine runs:

```console
uv add "skein-tracing-example @ git+https://github.com/iRavenIO/skein-platform#subdirectory=packages/tracing-example"
```

## Settings

`path` is the only setting: the file that gets the spans.

## Rules

- The core has masked the attributes. Add nothing that it has not seen.
- Raise when a batch cannot be sent. The core's exporter tries again; the tracer does not.

## What is here

| Path | What it is |
|---|---|
| [src/skein_tracing_example/](src/skein_tracing_example/README.md) | the code |
| [tests/](tests/README.md) | the tests, without network |

It is registered as `example` in the entry point group `skein.tracers`. It depends on the core, and on no other package of this repository.

## Test it

```console
uv run pytest templates/tracer -q                   # no network
uv run python scripts/readme.py templates/tracer    # the flow of this page
```

## Not finished

- The spans still go to a file, not to a backend.

## Documents

[docs/tracing-example.md](../../docs/tracing-example.md) explains the tracer in full. [tracer-example](../../wiki/tracer-example.md) is its generated page.
