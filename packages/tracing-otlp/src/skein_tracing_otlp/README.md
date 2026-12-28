# `skein_tracing_otlp`

The code of `skein-tracing-otlp`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `Otlp` and `OtlpError`, with `SKEIN_INTERFACE` and the version |
| [tracer.py](tracer.py) | `Otlp`: the settings, the address, the headers, the request, its errors |
| [encode.py](encode.py) | spans as the JSON of OTLP: their names and the attributes of OpenTelemetry; no input or output |
| `py.typed` | says that the package ships type hints |

What is sent, and what happens when that fails, is in [docs/tracing-otlp.md](../../../../docs/tracing-otlp.md).

```console
uv run pytest packages/tracing-otlp -q
```
