<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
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
uv add skein-executors-docker
```

or `pip install skein-executors-docker`. You also need the command `docker` or `podman`, and an image with `skein-core` and the packages of the project ([what the image needs](https://github.com/iRavenIO/skein-platform/blob/main/docs/executors-docker.md#the-image)).

## Settings

The options of an instance, in `[executors.<name>] options`. A wrong or unknown option is the problem `R005`, and nothing runs.

| Option | Meaning | Default |
|---|---|---|
| `image` | the image of the containers | none: it must be there |
| `command` | `docker` or `podman`, or a path to one of them | `docker` |
| `network` | the value of `--network` | that of the command |
| `user` | the value of `--user` | the user and group of the engine when the container writes into the folder of the runs, with Podman `--userns keep-id`; else that of the image |
| `cpu` | the most CPUs, `--cpus`: `"1.5"`, `4` | no limit |
| `memory` | the most memory, `--memory`: `"512m"`, `"16g"`, `"16Gi"` | no limit |
| `gpus` | the value of `--gpus`: `"all"`, `1` | none |

A tag can set `cpu`, `memory` and `gpus` for the lines that require it, in `[executors.<name>.tags.<tag>]`.

## What it does

| Name | What happens |
|---|---|
| `submit` | starts one container for a job, at most once |
| `wait`, `wait_any` | ask `inspect` until a container ended; a job over its time is stopped |
| `logs` | the output of the container, then `step.log` |
| `cancel` | `stop` with 5 s, then `rm --force --volumes` |
| `find` | the container of a job after the engine started again |
| `address` | where a job is reached on its network |

A container is removed when its result was read. No secret value is in an argument, a log or a file of Skein.

## Limits

- One machine for each instance. With a remote `DOCKER_HOST`, use the project mode `"snapshot"` or `"image"`.
- An instance does not limit how many containers run at once; `max_parallel` of the project does.
- `docker inspect` shows the variables of a running container, secrets included, to everybody who may use Docker on that machine.
- It has not been run with a real Podman, nor with Docker on Linux.

## Faults

| Message or sign | What to do |
|---|---|
| `options.image is missing` | name an image in `options` |
| `docker is not installed, or not on the PATH` | install it, or set `command` to its path |
| `options.command must be docker or podman, or a path to one of them` | a `command` with another name needs a full path, such as `/opt/bin/docker` |
| `the container did not start: …` | read the words of Docker after the colon: the image, the network or a limit is wrong |
| `wrote no result`, with `it used more memory than it may` | raise `memory` |
| `docker does not answer` after 30 s | check the daemon; the container named in the message may still run |
| `secrets: this type takes them from the environment of the engine` | remove the table `secrets` and set the variables where the engine runs |

Stopped containers that a dead engine left: `docker container prune --filter label=skein.run`.

## What is here

| Path | What it is |
|---|---|
| [src/skein_executors_docker/](https://github.com/iRavenIO/skein-platform/blob/main/packages/executors-docker/src/skein_executors_docker/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/executors-docker/tests/README.md) | the tests, with a stand-in for `docker` |

It is registered as `docker` in the entry point group `skein.executors`. It depends on the core, and on no other package of this repository.

## Test it

In a clone of the repository:

```console
uv run pytest packages/executors-docker -q                          # no Docker
uv run pytest packages/executors-docker/tests/live -m live -q -rs   # with Docker or Podman
uv run python scripts/readme.py packages/executors-docker           # the flow of this page
```

## Documents

[docs/executors-docker.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/executors-docker.md) explains the executor in full. [executor-docker](https://github.com/iRavenIO/skein-platform/blob/main/wiki/executor-docker.md) is its generated page.
