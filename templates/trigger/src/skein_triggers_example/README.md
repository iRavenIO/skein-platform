# `skein_triggers_example`

The code of `skein-triggers-example`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `ExampleTrigger`, with `SKEIN_INTERFACE` and the version |
| [trigger.py](trigger.py) | `ExampleTrigger` |
| `py.typed` | says that the package ships type hints |

It accepts no line and writes no file until `accepts` and `write` are written.

```console
uv run pytest templates/trigger -q
```
