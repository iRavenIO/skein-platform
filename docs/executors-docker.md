# `docker`, an executor for containers

Package `skein-executors-docker`, import `skein_executors_docker`. Each job is one container of Docker or Podman on the machine that the command `docker` or `podman` talks to. The engine needs that command and nothing else.

It passes the core's `executor_contract` with a real Docker, and with a stand-in for the command in `make check`. It has not run with a real Podman yet ([Tried with](#tried-with)).

## Use it

Lines without a tag stay beside the engine; a line with `REQUIRES … [container]` gets a container of its own.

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

```skein
  THEN the report is drawn from {data.file}
    REQUIRES a closed place to run in [container]
```

`skein plan` shows where each line runs. The type enforces the tag `container`; every other tag that the instance offers is a promise of yours.

## Options

A wrong or unknown option is the problem `R005`, and nothing runs.

| Option | Meaning | Default |
|---|---|---|
| `image` | the image of the containers | none: it must be there |
| `command` | `docker` or `podman`, or a path to one of them | `docker` |
| `network` | the value of `--network` | that of the command |
| `user` | the value of `--user` | see [Users](#users) |
| `cpu` | the most CPUs, `--cpus`: `"1.5"`, `4` | no limit |
| `memory` | the most memory, `--memory`: `"512m"`, `"16g"`. `"16Gi"` means the same as `"16g"` | no limit |
| `gpus` | the value of `--gpus`: `"all"`, `1` | none |

### Settings of tags

A tag can set `cpu`, `memory` and `gpus` for the lines that require it. One instance then runs small and large containers:

```toml
[executors.box]
type = "docker"
offers = ["container", "size:large"]
options = { image = "my-project:1", cpu = 1, memory = "2g" }

[executors.box.tags."size:large"]
cpu = 4
memory = "16g"
```

```skein
  THEN the report is drawn from {data.file}
    REQUIRES a closed place [container] AND a big one [size:large]
```

This line runs with `--cpus 4 --memory 16g`; a line that requires only `[container]` runs with `--cpus 1 --memory 2g`. What a tag does not set stays as in `options`. Two tags of one line that set the same key to different values are a plan problem.

A tag sets nothing else: `image`, `network`, `user` and `command` are the same for the whole instance. Another setting under a tag, or a wrong value, is `R005`. For a second image, make a second instance.

The package asks for Skein 0.9 or later, the first version with interface 1.

## The project and the run

| `project` | `store` | What the container sees |
|---|---|---|
| `"mounted"` (default) | `"direct"` (default) | the project and the folder of the runs, at the same paths as on the engine's machine |
| `"snapshot"` | `"sync"` | nothing of the machine; the worker takes the project and its files from the store |
| `"image"` | `"sync"` | nothing of the machine; the project is in the image |
| `"image"` | `"direct"` | the folder of the runs; the project is in the image |

`"sync"` needs a `[store] url` that the containers reach, so no `file://`. The engine and the containers use the same address. For a store in a container on this machine, `network = "container:<its name>"` puts the jobs beside it: `127.0.0.1:<port>` then works on both sides, when the store publishes the port under the same number.

With `"mounted"` a step in the container can read and change the whole project folder, `.env` included, as a step beside the engine can. Use `"snapshot"` when it must not; the snapshot leaves `.env` out. Files outside the project are not in the container.

## The image

`skein image build` of [skein-tools](https://github.com/iRavenIO/skein-tools/blob/main/docs/commands.md) makes one from the project's `uv.lock`: run it in the project, and write the name that it prints into `image`. While the packages of Skein are private, give the build a login with `--secret id=netrc,env=<variable>`; the token does not stay in the image. The live test runs with such an image. To make your own:

| It needs | Why |
|---|---|
| `python` on its `PATH`, with the same version of `skein` as the engine | the command of a container is `python -m skein.worker …` |
| the packages of the project's steps and drivers | the worker imports them |
| the package of the store's scheme, with `"sync"` | the worker opens the store |
| with `project = "image"`: the project, and its folder in `SKEIN_PROJECT_ROOT` | the worker looks there |
| `SKEIN_LOCK_HASH`, the SHA-256 of `uv.lock`, when it was built from one | a worker refuses a job that was planned with another `uv.lock` |

An `ENTRYPOINT` must run the command that it is given, as `tini --` does. An image that is not on the machine is pulled by the first job, and the run waits for it; pull a large one before.

## Secrets

- A value goes from the environment of the engine to the command, and from there into the container: `-e NAME`, never `-e NAME=value`. It is in no argument, log or file of Skein.
- The planner asks before the run. A name that the engine does not have is `P048`.
- A table `[executors.box.secrets]` is refused: this type has only one place to take values from.
- `docker inspect` shows the variables of a container, with their values, to everybody who may use Docker on that machine, as long as the container is there.

The other variables that a job names go the same way. `PATH`, `HOME`, `TMPDIR` and `PYTHONPATH` do not: the image has its own.

## Users

Only for `store = "direct"`, where the engine must read what the container writes. The container then runs with the user and group of the engine (`--user <uid>:<gid>`), or with Podman `--userns keep-id`. The option `user` replaces both. With Docker in rootless mode set `user = "0:0"`: there, root in the container is you.

## What happens to a container

| When | What |
|---|---|
| start | `run --detach --name <id of the job>`, with a dot for each slash of the id: `20261223-101112-ab12.7.run.1` |
| the job runs | `inspect`, for all jobs of the run at once, after 0.1 s and then more slowly, at most once a second |
| it ended | its output goes to the log, its result is read, and it is removed, with the volumes without a name that a `VOLUME` of its image gave it |
| its time is over, or the run is cancelled | `stop` with 5 s, then `rm --force --volumes`. The time counts from the start of the container, without the pull |
| the engine died | the container goes on. `skein resume` finds it by its name and waits for it; it does not start a second one |

| Result | When |
|---|---|
| `error`, "the container did not start" | the image is not there, the command is not installed, an option is refused by Docker |
| `crashed` | the container ended without a result, somebody removed it, or the command did not answer for 30 s |
| `timeout`, `interrupted` | as with every executor |

The output of the worker is in `step.log`, after the lines of `ctx.log`. With `"sync"` the worker sends `step.log` itself, and a copy of the output is in `worker.log` on the engine's machine.

When the engine dies in the moment between a result and the removal, the container stays, stopped. The label `skein.run` finds such containers:

```console
docker container prune --filter label=skein.run
```

## The engine in a container

`skein run <flow> --on box` runs the engine itself in a container and returns at once. It needs `store = "sync"`, and an image with this package too, because the engine there reads the whole configuration.

- The lines without tags run in the container of the engine.
- A line with `REQUIRES … [container]` needs the command `docker` where the engine is, and the container has none: it fails with "docker is not installed". For such a flow, run the engine on the machine, or place the tagged lines on an instance of another type.
- Without `--wait` nobody is there to collect the container of the engine. It stays, stopped, until you remove it: the command above, with the label `skein.run`, finds it.

## The address of a job

For a job that others talk to, the executor gives the address of the container on its network, `127.0.0.1` with `network = "host"`, and nothing with `network = "none"`. When the container has no address, as with Podman without root, it gives the published port. Nothing publishes a port today.

On macOS and Windows the address of a container is reached from other containers, not from the machine itself.

## Tried with

| Command | Contract suite and flow, in the three project modes |
|---|---|
| the stand-in of the tests, as `docker` and as `podman` | pass |
| Docker 29.10.1 (Docker Desktop 4.101.0, macOS, arm64) | pass, 66 tests, on 24 December 2026: with Core 0.9.2 and an image of `skein image build` whose packages came from the private repositories; with Core 0.9.1 and the image that the test makes |
| Podman | not run yet |

[The live test](../packages/executors-docker/tests/live/README.md) fills the last two rows.

Tried by hand with the same Docker: a new project of `skein init`, with an image of `skein image build --full`, `project = "image"` and `store = "direct"`. Its line with `[container]` ran in a container and passed.

Cases that must fail were tried too: an image that is not there, one without `python`, a network that is not there, more CPUs than the machine has, and `gpus` on a machine without one. Each ends the job, and the message has the words of Docker. So do a container that used more memory than it may, one that was killed, and one that somebody removed. The user of the engine needs no name in the image.

Not tried: Docker on Linux, where the owner of the files in a mounted folder matters more than on macOS; a machine with a GPU; and with Podman `--userns keep-id` and `--gpus`.

## Limits

- One machine for each instance. With a remote `DOCKER_HOST`, use `"snapshot"` or `"image"`: a folder of the engine's machine is not there.
- On a machine with SELinux, a mounted folder may need a label before a container can read it. The executor sets none.
- An instance does not limit how many containers run at the same time. `max_parallel` of the project does.
