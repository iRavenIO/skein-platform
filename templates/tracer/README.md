<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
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
uv add skein-tracing-example
```

## Settings

`path` is the only setting: the file that gets the spans.

## What it does

- The core has masked the attributes. Add nothing that it has not seen.
- Raise when a batch cannot be sent. The core's exporter tries again; the tracer does not.

## Limits

- The spans go to a file, not to a backend.

## Faults

No file of spans: check `use` and `path` in `[tracing]`.

## What is here

| Path | What it is |
|---|---|
| [src/skein_tracing_example/](https://github.com/iRavenIO/skein-platform/blob/main/packages/tracing-example/src/skein_tracing_example/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/tracing-example/tests/README.md) | the tests, without network |

It is registered as `example` in the entry point group `skein.tracers`. It depends on the core, and on no other package of this repository.

## Test it

```console
uv run pytest templates/tracer -q                   # no network
uv run python scripts/readme.py templates/tracer    # the flow of this page
```

## Documents

[docs/tracing-example.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/tracing-example.md) explains the tracer in full. [tracer-example](https://github.com/iRavenIO/skein-platform/blob/main/wiki/tracer-example.md) is its generated page.
