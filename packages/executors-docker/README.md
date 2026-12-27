<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/logo/skein-white.svg">
  <img src="../../docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-executors-docker

An executor of Skein that runs each job in a container of Docker or Podman.

```skein
FLOW: Greet from a container

  WHEN pick {input.name}
    AS [name]
    REQUIRES a closed place [container]
  RETURN {name.value}
```

```text
$ skein plan flows/greet.skein --input name=Ada
flows/greet.skein  inputs: name

line     sentence                name  step  runs on
line 3   WHEN pick {input.name}  name  Pick  box
         tags: container
         settings: {"image": "my-project:1", "memory": "2g"}
line 6   RETURN {name.value}     -           local

ok       1 step, no problems
$ skein run flows/greet.skein --input name=Ada
flows/greet.skein  1 line

ok       line 3  pick {input.name}                                         0.6 s

passed   1 line in 0.6 s
         returned value: "Ada"
         see it with: skein show 20261225-054454-3343
```

## The files of this flow

The flow asks for a place with the tag `container`. The settings of the project say what that place is:

```toml
# skein.toml
[executors]
order = ["local", "box"]

[executors.local]
type = "local"

[executors.box]
type = "docker"
offers = ["container"]
options = { image = "my-project:1", memory = "2g" }
```

A line without the tag runs beside the engine.

## Install

The package is needed where the engine runs:

```console
uv add "skein-executors-docker @ git+https://github.com/iRavenIO/skein-platform@0.1.3#subdirectory=packages/executors-docker"
```

You also need the command `docker` or `podman`, and an image with `skein` and the packages of the project ([what the image needs](../../docs/executors-docker.md#the-image)).

## Settings

`image` is the only option that must be there. A tag can set `cpu`, `memory` and `gpus` for the lines that require it. All options: [the table](../../docs/executors-docker.md#options).

## Rules

- A submitted job runs at most once. The executor never tries again by itself.
- When it cannot tell whether a job ran, the result has the reason `crashed`.
- No secret value is in an argument, a log or a file.
- A container is removed when its result was read.

## What is here

| Path | What it is |
|---|---|
| [src/skein_executors_docker/](src/skein_executors_docker/README.md) | the code |
| [tests/](tests/README.md) | the tests, with a stand-in for `docker` |

It is registered as `docker` in the entry point group `skein.executors`. It depends on the core, and on no other package of this repository.

## Test it

```console
uv run pytest packages/executors-docker -q                          # two minutes, no Docker
uv run pytest packages/executors-docker/tests/live -m live -q -rs   # with Docker or Podman
uv run python scripts/readme.py packages/executors-docker           # the flow of this page
```

## Not finished

- It has not run with a real Podman, nor with Docker on Linux. [The live test](tests/live/README.md) is written for that.

## Documents

[docs/executors-docker.md](../../docs/executors-docker.md) explains the executor in full. [executor-docker](../../wiki/executor-docker.md) is its generated page.
