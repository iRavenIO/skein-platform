# The live test of `skein-executors-docker`

The executor with a real Docker or Podman. The other tests of the package use a stand-in for the command.

| File | What it is |
|---|---|
| [test_docker.py](test_docker.py) | the core's `executor_contract` and the flow of [the tickets](../project/README.md), each with the project mounted, as a snapshot and in the image |
| [skein_live_store.py](skein_live_store.py) | a run store in the memory of a small HTTP server, which runs in a container: `snapshot` and `image` need a store that both sides reach |

## Use it

You need Docker or Podman, and network access: the image is built from `python:<version>-slim`.

```console
uv run pytest packages/executors-docker/tests/live -m live -q -rs
```

With the image that a user has, made by `skein image build`:

```console
cd my-project && uv run skein image build      # then write the name that it prints into skein.toml
SKEIN_DOCKER_LIVE_PROJECT=<path of my-project> uv run pytest packages/executors-docker/tests/live -m live -q -rs
```

The packages of Skein are private, so the build needs a login: `--secret` in [the document of the command](https://github.com/iRavenIO/skein-tools/blob/main/docs/commands.md#a-login-for-private-repositories).

The project has one executor instance with an `image`, and its `uv.lock` names the same `skein` as the one here. The test puts its store and the project of the tickets on top of that image. Without the variable it makes an image from `python:<version>-slim` and the installed `skein`.

It takes the first of `docker` and `podman` that answers. `SKEIN_DOCKER_LIVE_COMMAND=podman` names one. When none answers, the tests are skipped and say so.

It makes two images, a network and the container of the store with the name `skein-test-<8 letters>`, and the containers of the jobs with `skein-test-` in front of their usual name. It removes them at the end, by name, and fails when a container of a job is left. What the build downloaded stays in the build cache of Docker.

## Rules

- Marked `live`, so `make check` leaves it out. `tests/test_live.py` runs its flows with the stand-in, so that this file does not break unseen.
- The store listens on 127.0.0.1 of the machine and has no password. It holds only what the test wrote.

## Not finished

It passed with Docker 29.10.1 on macOS. It has not run with Podman, nor on Linux. When it has, write the versions into [docs/executors-docker.md](../../../../docs/executors-docker.md#tried-with).
