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
| `span_names` | `name`: a span is named after what ran. `kind`: the names `skein.run`, `skein.line` and so on, for a dashboard that is built on them. Any other value is an error | `name` |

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

## Odin

Saga is the trace service of Odin. The endpoint has the path `/saga/v1/otlp`:

```toml
[tracing]
use = "otlp"
endpoint = "https://<your Odin>/saga/v1/otlp"
```

The key needs the scope `saga.ingest`:

```console
export SKEIN_SERVICES__TRACING__HEADERS="Authorization=Bearer $SAGA_KEY"
```

Saga keeps only the attributes that it knows from OpenTelemetry. **All `skein.*` attributes are dropped**, so the name of a span is what says which line or call it was. Saga refuses a span with a name of more than 200 characters, so [a long name is cut](#what-is-sent). Saga drops `skein.name`, which has all of it. Saga keeps:

- the name, the times, the status and the place of a span in its trace;
- the model, the provider, the session and the number of tokens;
- `gen_ai.operation.name`, `gen_ai.agent.name`, `error.type` and `service.name`;
- the prompt and the answer, when Saga is set to keep content.

This was not tried against a running Odin. On 28 December 2026 the spans of two runs with fake calls, one of them with a scenario name of 310 characters, went through the reader and the checks of Saga 0.6.2. All 20 spans of each run were taken, and each had its parent.

## What is sent

One request holds at most 500 spans and one resource, that of the run, with `service.name` and `skein.run_id`.

| Span | Name, for example | With `span_names = "kind"` | Kind |
|---|---|---|---|
| the run | the flow: `poems` | `skein.run` | internal |
| a branch | the scenario, with the number of its pass: `Write one 2`; the first branch is `root` | `skein.branch` | internal |
| a line | the step, or the called scenario: `write`, `RUN Write one` | `skein.line` | internal |
| an attempt | the phase and its number: `run 1` | `skein.attempt` | internal |
| a driver call | the binding and the capability: `model.complete` | `skein.call` | client |
| a retry of that call | the number of the try: `try 2` | `skein.retry` | client |

- A name is made of names from the source of the project, never of the text of a line or of an input. The core masks the secrets in a name, as in an attribute. As everywhere, a secret of fewer than 4 characters is not masked.
- A name of more than 200 characters is cut to 200, and `…` marks the cut. The number of a pass stays at its end, and a `***` is not cut in two. `skein.name` has all of the name. Saga of Odin refuses a span with a longer name.
- The attribute `skein.kind` has the kind (`run`, `line` and so on) and `skein.name` has the name, with either setting. The attributes of the core keep their names, all with `skein.` in front.
- Text, numbers, truth values and lists of one simple type go as they are. Anything else, such as `skein.settings`, goes as its JSON text.
- A span that failed has the status `error`, with the message, the reason or the kind of the error. It also has [`error.type`](https://github.com/open-telemetry/semantic-conventions/blob/v1.46.0/docs/registry/attributes/error.md): the reason or the kind of the error, or `_OTHER` when there is none.

### The run

| Attribute | Value |
|---|---|
| `gen_ai.operation.name` | `invoke_workflow` |
| `gen_ai.agent.name` | the name of the flow |
| `session.id` | the id of the run |

The conventions for generative AI [name a workflow with `gen_ai.agent.name`](https://github.com/open-telemetry/semantic-conventions-genai/blob/v0.1.0/docs/gen-ai/gen-ai-agent-spans.md); their version 0.1.0 [removed `gen_ai.workflow.name`](https://github.com/open-telemetry/semantic-conventions-genai/blob/v0.1.0/CHANGELOG.md).

A [session](https://github.com/open-telemetry/semantic-conventions/blob/v1.46.0/docs/general/session.md) is the time of all activities of an application, with an id of its own. The conventions describe it for client applications, and [keep it in their client-side repository](https://github.com/open-telemetry/semantic-conventions-client-side/blob/main/docs/attributes/session.md). Skein takes a run as one session: it keeps its id when it is resumed, and a rerun is a new one. `gen_ai.conversation.id` is not used, since a run is no conversation.

### Calls of a model

They also have the attributes that OpenTelemetry names for them:

| Attribute | From |
|---|---|
| `gen_ai.operation.name` | [the word of OpenTelemetry](https://github.com/open-telemetry/semantic-conventions-genai/blob/v0.1.0/docs/gen-ai/gen-ai-spans.md) for the capability of the contract `Model`: `chat` for `complete` and `structured`, `embeddings` for `embed`. Left out for any other |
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
