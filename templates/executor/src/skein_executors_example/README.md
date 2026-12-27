# `skein_executors_example`

The code of `skein-executors-example`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `ExampleExecutor`, with `SKEIN_INTERFACE` and the version |
| [executor.py](executor.py) | `ExampleExecutor` |
| `py.typed` | says that the package ships type hints |

Each job is a process on this machine, as with the core's `local`. Replace the methods one by one.

```console
uv run pytest templates/executor -q
```
