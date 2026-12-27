# Tests of `skein-stores-s3`

| File | What it is |
|---|---|
| [test_contract.py](test_contract.py) | the core's `store_contract`: a bucket that knows the condition, one that keeps versions, and one that ignores the condition |
| [test_store.py](test_store.py) | URLs and keys, the probe, a lost answer, files in parts, errors |
| [test_flow.py](test_flow.py) | whole runs of [project/](project/README.md) |
| [test_once.py](test_once.py) | the records of `ONCE` after a lost answer and a skipped line: the same in the bucket as in a folder |
| [test_live.py](test_live.py) | the live test, against the server of the tests |
| [live/](live/README.md) | the test with a real store, marked `live` |
| [remote_store/](remote_store/README.md) | the core's example, for the live test |
| [conftest.py](conftest.py) | the server: `moto` on 127.0.0.1, with buckets that behave differently and requests that fail on demand |

Without `live/`, they use no network and no key of anyone. The server answers one request at a time, because `moto` does not decide between two writers at the same moment as a real store does.

```console
uv run pytest packages/stores-s3 -q
```
