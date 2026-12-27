# `skein_tracing_example`

The code of `skein-tracing-example`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `ExampleTracer`, with `SKEIN_INTERFACE` and the version |
| [tracer.py](tracer.py) | `ExampleTracer` |
| `py.typed` | says that the package ships type hints |

Each span becomes one line of JSON in the file `path`. Replace `export`.

```console
uv run pytest templates/tracer -q
```
