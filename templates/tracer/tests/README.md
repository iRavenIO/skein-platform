# Tests of `skein-tracing-example`

| File | What it is |
|---|---|
| [test_example.py](test_example.py) | what `ExampleTracer` promises |

They use no network and need no installed service. A test against a real one is marked `live` and goes in `tests/live/`.

```console
uv run pytest templates/tracer -q
```
