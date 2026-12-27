# The project of the tests

One flow, [flows/poems.skein](flows/poems.skein), that asks a model for poems: one line, and an outline with two passes at a time. [drivers.py](drivers.py) has the model and a notebook, both without a network. Each prompt fails once, so every call of the model has a retry (`SilentModel` never answers; one test puts it in), and each prompt starts with the secret `POEM_KEY`, which must not be in a trace.

The address of the receiver comes from the environment that [test_flow.py](../test_flow.py) sets. `max_capture_bytes` is small, so that a long prompt is cut.

```console
uv run pytest packages/tracing-otlp/tests/test_flow.py -q
```
