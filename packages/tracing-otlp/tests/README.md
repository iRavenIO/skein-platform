# Tests of `skein-tracing-otlp`

| File | What it is |
|---|---|
| [test_contract.py](test_contract.py) | the core's `tracer_contract` |
| [test_encode.py](test_encode.py) | what a span becomes: names, times, values, errors, the run, calls of a model |
| [test_send.py](test_send.py) | the address, the headers, batches, refusals, no secret in an error |
| [test_flow.py](test_flow.py) | whole runs of [project/](project/README.md): the tree, the names, the masking, the size cut, a receiver that fails |
| [test_live.py](test_live.py) | the live test, against the receiver of the tests |
| [live/](live/README.md) | the test with a real receiver, marked `live` |
| [conftest.py](conftest.py) | the receiver: an HTTP server on 127.0.0.1 that answers as a test says, and the check of each request against the OTLP schema |

Without `live/`, they use no network.

```console
uv run pytest packages/tracing-otlp -q
```
