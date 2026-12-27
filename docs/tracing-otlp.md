# `otlp`, a tracer

Package `skein-tracing-otlp`, import `skein_tracing_otlp`. It sends the spans of a run to an OpenTelemetry backend: a collector, Langfuse, or any other receiver that takes OTLP as JSON over HTTP. It needs nothing but the core and the standard library.

What a span is, and what is kept of a call, is in the [core's docs 17](https://github.com/iRavenIO/Skein/blob/main/docs/17-settings-and-services.md#tracing).

## Use it

```toml
# skein.toml
[tracing]
use = "otlp"
endpoint = "http://localhost:4318"
service_name = "pet-shop"
```

`skein config services.tracing` shows the settings and where each comes from.

## Settings

| Setting | Meaning | Default |
|---|---|---|
| `endpoint` | the address of the receiver. `/v1/traces` is added when it is not at the end. A user, a query or a fragment in it is refused | needed |
| `headers` | headers for each request, a secret | none |
| `timeout` | seconds to wait for the receiver | 5 |
| `service_name` | `service.name` of the spans | `skein` |

`use` and `max_capture_bytes` in the same table belong to the core. Keep `timeout` below 8: after the end of a run the core sends what is left for 8 seconds.

**Headers** come only from the environment, in `SKEIN_SERVICES__TRACING__HEADERS`. The form is that of `OTEL_EXPORTER_OTLP_HEADERS`: `name=value`, with commas between them. In a value, write a comma as `%2C` and a percent sign as `%25`. No value stands in an error or a log. Use `https` for a receiver on another machine: with `http` the headers and the prompts can be read on the way.

The variables `HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY` count.

## Langfuse

The endpoint has the path `/api/public/otel`, and the key is the public and the secret key of the project as Basic authentication:

```toml
[tracing]
use = "otlp"
endpoint = "https://cloud.langfuse.com/api/public/otel"
```

```console
export SKEIN_SERVICES__TRACING__HEADERS="Authorization=Basic $(printf '%s' "$LANGFUSE_PUBLIC_KEY:$LANGFUSE_SECRET_KEY" | base64 | tr -d '\n')"
```

For a Langfuse of your own, or another region, only the host differs. This is what [Langfuse documents](https://langfuse.com/integrations/native/opentelemetry/migration-to-v4); it has not been tried yet, and neither has how Langfuse shows the prompt and the answer.

## What is sent

One request holds at most 500 spans and one resource, that of the run, with `service.name` and `skein.run_id`.

| Span | Name | Kind |
|---|---|---|
| the run | `skein.run` | internal |
| a branch | `skein.branch` | internal |
| a line | `skein.line` | internal |
| an attempt | `skein.attempt` | internal |
| a driver call | `skein.call` | client |
| a retry of that call | `skein.retry` | client |

- The name that the core gives, such as `model.complete` or `run 1`, is the attribute `skein.name`. The attributes of the core keep their names, all with `skein.` in front.
- Text, numbers, truth values and lists of one simple type go as they are. Anything else, such as `skein.settings`, goes as its JSON text.
- A span that failed has the status `error`, with the message, the reason or the kind of the error.

### Calls of a model

They also have the attributes that OpenTelemetry names for them:

| Attribute | From |
|---|---|
| `gen_ai.system` | the setting `profile`, or else the driver: `OpenAIModel` is `openai`. Left out for a class that does not say it |
| `gen_ai.request.model` | the setting `model` |
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | what the driver told |

With `capture: full`, the default for a model, the prompt and the answer are two events of the span and not attributes:

| Event | Attribute | At |
|---|---|---|
| `gen_ai.content.prompt` | `gen_ai.prompt`: the parameters of the call as JSON | the start of the call |
| `gen_ai.content.completion` | `gen_ai.completion`: the answer, as JSON when it is not a text | its end |

`capture: meta` in the configuration of the binding sends neither. For any other driver with `capture: full`, the content is in `skein.request` and `skein.answer`.

A call counts as one of a model when its contract is `Model`, also when it failed before the provider told any tokens. A call of another contract that told its tokens, such as a decision service, counts too.

### Secrets and size

The core masks the attributes before the tracer gets them, and cuts a request or an answer at `max_capture_bytes`. `skein.content` then has the path of the file in the run folder that says how long the whole text was. The tracer cuts nothing and adds nothing that the core has not seen.

## When it fails

The tracer sends each batch once. When that fails, the core's exporter sends the batch again, after 0.5 s, 1 s, 2 s and so on. A batch that the receiver will never take is not sent again: its spans are lost, and the next ones follow. **A run never fails for its trace**: it ends with one warning, such as "3 spans were lost: …". `tracing.json` in the run folder has the last error in `error`, the number of lost spans in `lost`, and the last reason for a loss in `lost_reason`.

| What happened | What the tracer does |
|---|---|
| no connection, no answer in time, any status that is not 2xx and not in the next row | an error with the address, the status and the start of the answer. The batch comes again |
| the status 400, 413 or 422: the batch is wrong or too large | the whole batch is lost, with the same text as the reason |
| a redirect | the same. It is not followed, since it could take the headers to another host |
| a wrong setting | the same, with the name of the setting |
| the receiver took the request and rejected some spans, or all | those are lost, with the reason that the receiver gave: OTLP forbids to send the request again |

A batch can arrive twice, for example when the answer was lost. Its spans have the same ids.

## Limits

- A batch that is refused as a whole takes its good spans with it: up to 100, the most that the core gives at once. When the reason is the size (413), lower `max_capture_bytes`.
- There is no gRPC, no protobuf and no compression.

## Try it with your backend

| Receiver | Contract suite |
|---|---|
| the receiver of the tests, which checks each request against the OTLP schema | passes |
| an OpenTelemetry collector | not run yet |
| Langfuse | not run yet |

[The live test](../packages/tracing-otlp/tests/live/README.md) fills the other rows:

```console
SKEIN_OTLP_TEST_ENDPOINT=http://localhost:4318 \
  uv run pytest packages/tracing-otlp/tests/live -m live -q -rs
```
