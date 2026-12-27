# Tests of `skein-stores-example`

| File | What it is |
|---|---|
| [test_example.py](test_example.py) | the core's `store_contract`, and what else `ExampleStore` promises |

They use no network and need no installed service. A test against a real one is marked `live` and goes in `tests/live/`.

```console
uv run pytest templates/store -q
```
