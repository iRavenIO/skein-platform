# `skein_stores_example`

The code of `skein-stores-example`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `ExampleRoot` and `ExampleStore`, with `SKEIN_INTERFACE` and the version |
| [store.py](store.py) | `ExampleStore` |
| `py.typed` | says that the package ships type hints |

The objects are files in the folder that the URL names. Replace the methods of the root one by one.

```console
uv run pytest templates/store -q
```
