# `skein_executors_docker`

The code of `skein-executors-docker`.

| File | What it is |
|---|---|
| [\_\_init\_\_.py](__init__.py) | exports `DockerExecutor`, with `SKEIN_INTERFACE` and the version |
| [executor.py](executor.py) | `DockerExecutor`: when a container starts, is over, is found again and is removed |
| [command.py](command.py) | `Command`: one method for each call of `docker` or `podman`, and `Container`, what `inspect` says |
| [options.py](options.py) | `Options`: the options of an instance or the settings of a job, checked, as arguments; `check_tag` for the settings of a tag |
| `py.typed` | says that the package ships type hints |

Only `command.py` starts a process. It gives values to `docker` in its environment, so no argument has one.

```console
uv run pytest packages/executors-docker -q
```
