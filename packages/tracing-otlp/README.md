<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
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
uv add skein-tracing-otlp
```

or `pip install skein-tracing-otlp`. You also need a receiver that takes OTLP as JSON over HTTP.

## Settings

In the table `[tracing]`:

| Setting | Meaning | Default |
|---|---|---|
| `endpoint` | the address of the receiver. `/v1/traces` is added when it is not at the end. A user, a query or a fragment in it is refused | none: it must be there |
| `headers` | headers for each request, `name=value` with commas between them; a secret, only from `SKEIN_SERVICES__TRACING__HEADERS` | none |
| `timeout` | seconds to wait for the receiver | 5 |
| `service_name` | `service.name` of the spans | `skein` |

`use` and `max_capture_bytes` in the same table belong to the core. The address for [Langfuse](https://github.com/iRavenIO/skein-platform/blob/main/docs/tracing-otlp.md#langfuse) is in the document.

## What it does

`export` gets the finished spans from the core and sends them in requests of at most 500. It raises when a batch was not taken, and the core's exporter tries again. For the answers 400, 413 and 422, and for spans that the receiver rejects, it raises the core's `SpansLost`: those do not come again. A run never fails for its trace. The core has masked the attributes, and no value of a header is in an error.

## Limits

- OTLP as JSON over HTTP only: no gRPC, no protobuf, no compression.
- A redirect is not followed, so that the headers do not reach another host.
- It has not been run with a real collector or with Langfuse.

## Faults

| Message or sign | What to do |
|---|---|
| `endpoint must be an address such as http://localhost:4318` | give `http` or `https` and a host |
| `headers: entry 1 is not name=value` | correct the variable; write a comma in a value as `%2C` |
| `… answered 401 …` | check the key in the headers |
| `… spans were lost: …` | read the reason; for 413 lower `max_capture_bytes` |

`tracing.json` in the run folder has the last error and the number of lost spans.

## What is here

| Path | What it is |
|---|---|
| [src/skein_tracing_otlp/](https://github.com/iRavenIO/skein-platform/blob/main/packages/tracing-otlp/src/skein_tracing_otlp/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/tracing-otlp/tests/README.md) | the tests, with a receiver of their own |

It is registered as `otlp` in the entry point group `skein.tracers`. It depends on the core and the standard library.

## Test it

In a clone of the repository:

```console
uv run pytest packages/tracing-otlp -q                          # no network
uv run pytest packages/tracing-otlp/tests/live -m live -q -rs   # with a real receiver
uv run python scripts/readme.py packages/tracing-otlp           # the flow of this page
```

## Documents

[docs/tracing-otlp.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/tracing-otlp.md) explains the tracer in full. [tracer-otlp](https://github.com/iRavenIO/skein-platform/blob/main/wiki/tracer-otlp.md) is its generated page.
