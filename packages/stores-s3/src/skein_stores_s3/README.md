# `skein_stores_s3`

The code of `skein-stores-s3`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `S3Root` and `S3Store`, with `SKEIN_INTERFACE` and the version |
| [store.py](store.py) | `S3Store`, and `S3Root` with the requests |
| `py.typed` | says that the package ships type hints |

Every request goes through `S3Root._request`, which tries again and makes the errors of the core. The client is that of `skein_drivers_s3`. How it behaves is in [docs/stores-s3.md](../../../../docs/stores-s3.md).

```console
uv run pytest packages/stores-s3 -q
```
