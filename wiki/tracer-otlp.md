# Tracer `otlp`

Sends the spans of a run to an OpenTelemetry backend.

The backend is a collector, Langfuse, or another receiver of OTLP as JSON over HTTP.

Package `skein-tracing-otlp` · group `skein.tracers` · interface 1

## Notes

```toml
# skein.toml
[tracing]
use = "otlp"
endpoint = "http://localhost:4318"
service_name = "pet-shop"
```

What is sent, the address and the headers for Langfuse, and what happens when the receiver fails: [docs/tracing-otlp.md](../docs/tracing-otlp.md).

## Use

```toml
[tracing]
use = "otlp"
```

Install: `uv add skein-tracing-otlp`

## Settings

| Setting | Type | Default | Secret | Doc | YAML key | Environment variable |
|---|---|---|---|---|---|---|
| `endpoint` | str | required | no | The address of the receiver, such as http://localhost:4318. /v1/traces is added when it is not there. | `endpoint` | `SKEIN_SERVICES__TRACING__ENDPOINT` |
| `headers` | str \| None | null | yes | Headers for each request: name=value, with commas between them. A comma or a percent sign in a value is written as %2C or %25. | none: environment only | `SKEIN_SERVICES__TRACING__HEADERS` |
| `timeout` | float | 5.0 | no | Seconds to wait for the receiver. | `timeout` | `SKEIN_SERVICES__TRACING__TIMEOUT` |
| `service_name` | str | "skein" | no | The service.name of the spans. | `service_name` | `SKEIN_SERVICES__TRACING__SERVICE_NAME` |
| `span_names` | str | "name" | no | The names of the spans: "name" says what ran, such as model.complete; "kind" gives skein.run, skein.line and so on. | `span_names` | `SKEIN_SERVICES__TRACING__SPAN_NAMES` |
