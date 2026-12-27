# The project of the tests

The example [`tickets`](https://github.com/iRavenIO/Skein/tree/main/examples/tickets) of the core, without its flow `welcome` and without `skein.toml`: each test writes that file for the way in which it runs. One line, `[draft]`, `REQUIRES [container]`. The other lines run beside the engine.

When the example of the core changes, copy it again from a clone of Skein beside this repository:

```console
cp ../Core/examples/tickets/flows/answer-tickets.skein packages/executors-docker/tests/project/flows/
```
