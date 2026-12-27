<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/logo/skein-white.svg">
  <img src="../../docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-tracing-otlp

A tracer of Skein that sends the spans of a run to an OpenTelemetry backend, such as a collector or Langfuse.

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

passed   1 line in 0.3 s
         returned value: "Ada"
         see it with: skein show 20261225-054501-0285
$ cat .runs/20261225-054501-0285/tracing.json
{"seq": 8, "failed": 0, "unsent": 0, "error": null, "lost": 0, "lost_reason": null}
```

## The files of this flow

The flow does not name the tracer. The settings of the project name the receiver:

```toml
# skein.toml
[tracing]
use = "otlp"
endpoint = "http://localhost:4318"
```

In `tracing.json`, `failed`, `unsent` and `lost` are 0: the receiver took every span. The spans say what ran, for how long, and what a model was asked.

## Install

The package is needed where the engine runs:

```console
uv add "skein-tracing-otlp @ git+https://github.com/iRavenIO/skein-platform@0.1.3#subdirectory=packages/tracing-otlp"
```

You also need a receiver that takes OTLP as JSON over HTTP.

## Settings

Headers with a key come from the environment, in `SKEIN_SERVICES__TRACING__HEADERS`. All settings: [the table](../../docs/tracing-otlp.md#settings). The address for Langfuse: [Langfuse](../../docs/tracing-otlp.md#langfuse).

## Rules

- The core has masked the attributes. The tracer adds nothing that the core has not seen.
- It raises when a batch was not taken. The core's exporter tries again; the tracer does not.
- It raises the core's `SpansLost` only for an answer that would be the same the next time. Those spans do not come again.
- No value of a header is in an error.

## What is here

| Path | What it is |
|---|---|
| [src/skein_tracing_otlp/](src/skein_tracing_otlp/README.md) | the code |
| [tests/](tests/README.md) | the tests, with a receiver of their own |

It is registered as `otlp` in the entry point group `skein.tracers`. It depends on the core and the standard library, and on no other package of this repository.

## Test it

```console
uv run pytest packages/tracing-otlp -q                          # no network
uv run pytest packages/tracing-otlp/tests/live -m live -q -rs   # with a real receiver
uv run python scripts/readme.py packages/tracing-otlp           # the flow of this page
```

## Not finished

- It has not run with a real collector or with Langfuse yet. [The live test](tests/live/README.md) is written for that.

## Documents

[docs/tracing-otlp.md](../../docs/tracing-otlp.md) explains the tracer in full. [tracer-otlp](../../wiki/tracer-otlp.md) is its generated page.
