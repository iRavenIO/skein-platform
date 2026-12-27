# Tests of `skein-executors-docker`

| File | What it is |
|---|---|
| [test_contract.py](test_contract.py) | the core's `executor_contract`: mounted, snapshot and image with `docker`, mounted with `podman` |
| [test_options.py](test_options.py) | the arguments of `run`, each option, the settings of tags, and what is refused |
| [test_executor.py](test_executor.py) | containers that do not start or are gone, a command that does not answer, secrets, logs, the address |
| [test_flow.py](test_flow.py) | whole runs of [project/](project/README.md) with one line in a container; two lines with different tags; a resume after the engine died |
| [test_live.py](test_live.py) | the flows of the live test, with the stand-in |
| [live/](live/README.md) | the test with a real Docker or Podman, marked `live` |
| [fake_docker.py](fake_docker.py) | the stand-in for `docker` and `podman`: it runs the worker as a process of this machine |
| [conftest.py](conftest.py) | puts the stand-in in place for every test, and a run without an engine |

Without `live/`, they use no network and never start the real command. The stand-in takes only the flags that it knows, gives a container no variable that the arguments do not name, and refuses a mount whose folder is not there.

```console
uv run pytest packages/executors-docker -q
```
