# Tests of `skein-triggers-example`

| File | What it is |
|---|---|
| [test_example.py](test_example.py) | what `ExampleTrigger` promises |

They use no network and need no installed service. A test against a real one is marked `live` and goes in `tests/live/`.

```console
uv run pytest templates/trigger -q
```
