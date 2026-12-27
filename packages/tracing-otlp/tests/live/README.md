# The live test of `skein-tracing-otlp`

The tracer with a real receiver. The other tests of the package use one of their own.

| File | What it is |
|---|---|
| [test_otlp.py](test_otlp.py) | the core's `tracer_contract`, and one trace with a call of a model to look at in the backend |

## Use it

```console
SKEIN_OTLP_TEST_ENDPOINT=http://localhost:4318 \
  uv run pytest packages/tracing-otlp/tests/live -m live -q -rs
```

| Variable | Meaning |
|---|---|
| `SKEIN_OTLP_TEST_ENDPOINT` | the address, as in the setting `endpoint` |
| `SKEIN_OTLP_TEST_HEADERS` | the headers, as in the setting `headers`. Take a key from Vault into the environment of this one command |

Without the address the tests are skipped and say so. The spans have the service name `skein-live-test`. The test cannot remove them from the backend: use a project that is there for tests.

It prints `trace <id>`. Open that trace and look: six spans, one inside the other, and the prompt and the answer on `skein.call`. Then write the result into the table in [docs/tracing-otlp.md](../../../../docs/tracing-otlp.md#try-it-with-your-backend).

## Rules

Marked `live`, so `make check` leaves it out. `tests/test_live.py` runs it against the receiver of the tests, so that this file does not break unseen.

## Not finished

It has not run with a real receiver.
