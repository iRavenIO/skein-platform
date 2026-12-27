# Questions

Answers about the packages of skein-platform. The outputs are from real runs with the stand-ins of the tests in the place of Docker, the S3 store and the trace receiver. `...` marks lines that were left out.

The flow of the container answers:

```skein
FLOW: Greet from a container

  WHEN pick {input.name}
    AS [name]
    REQUIRES a closed place [container]
  RETURN {name.value}
```

- [How do I install a package?](#how-do-i-install-a-package)
- [How do I run a step in a container?](#how-do-i-run-a-step-in-a-container)
- [Which of my lines run in the container?](#which-of-my-lines-run-in-the-container)
- [Why does it say that no executor offers my tag?](#why-does-it-say-that-no-executor-offers-my-tag)
- [Why does it say "options.image is missing"?](#why-does-it-say-optionsimage-is-missing)
- [Why did the container not start?](#why-did-the-container-not-start)
- [What happens when the Docker daemon does not answer?](#what-happens-when-the-docker-daemon-does-not-answer)
- [How do I keep my runs in S3?](#how-do-i-keep-my-runs-in-s3)
- [Can I see a run from another machine?](#can-i-see-a-run-from-another-machine)
- [Why does my run stop with exit status 4 and "no such bucket"?](#why-does-my-run-stop-with-exit-status-4-and-no-such-bucket)
- [How do I send traces to my collector?](#how-do-i-send-traces-to-my-collector)
- [My run passed but no trace arrived. Where is the error?](#my-run-passed-but-no-trace-arrived-where-is-the-error)
- [Is there an executor for Kubernetes?](#is-there-an-executor-for-kubernetes)

## How do I install a package?

Add only the packages that the project uses.

```console
uv add skein-executors-docker     # or: pip install skein-executors-docker
uv add skein-stores-s3
uv add skein-tracing-otlp
```

The core is `skein-core`: `uv add skein-core` or `pip install skein-core`.

More: [the packages](../packages/README.md)

## How do I run a step in a container?

Add an executor of type `docker` that offers a tag, and let the line require the tag.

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

```text
$ skein run flows/greet.skein --input name=Ada
flows/greet.skein  1 line

ok       line 3  pick {input.name}                                         1.1 s

passed   1 line in 1.1 s
         returned value: "Ada"
...
```

The image needs the same version of Skein as the engine.

More: [the Docker executor](executors-docker.md)

## Which of my lines run in the container?

`skein plan` shows it in the column `runs on`, and runs nothing.

```text
$ skein plan flows/greet.skein --input name=Ada
flows/greet.skein  inputs: name

line     sentence                name  step  runs on
line 3   WHEN pick {input.name}  name  Pick  box
         tags: container
         settings: {"image": "my-project:1", "memory": "2g"}
line 6   RETURN {name.value}     -           local

ok       1 step, no problems
```

More: [the Docker executor](executors-docker.md#use-it)

## Why does it say that no executor offers my tag?

No instance in `[executors]` has the tag of `REQUIRES` in its `offers`.

```text
failed   flows/greet.skein:5:5  P022
         no executor instance offers the tag container
         Add the tag to the `offers` of an instance in [executors].
         REQUIRES names what an executor offers.
```

More: [the Docker executor](executors-docker.md#use-it)

## Why does it say "options.image is missing"?

An instance of type `docker` has no image unless you name one.

```text
$ skein check
failed   skein.toml:1:1  R005
         executors.box: options.image is missing: the image that has skein
...
```

A wrong value, such as `memory = "2 gigabytes"`, is also `R005`, with `options.memory must be a size, such as "512m", "16g" or "16Gi"`.

More: [options](executors-docker.md#options)

## Why did the container not start?

The words of Docker after the colon say why: the image, the network or a limit is wrong. With an image that is not there:

```text
$ skein run flows/greet.skein --input name=Ada
...
         try 3 failed: the container did not start: Unable to find image
         'nothing:1' locally; docker: Error response from daemon: pull access
         denied for nothing:1
...
```

A `command` that is not there says `... is not installed, or not on the PATH`.

More: [options](executors-docker.md#options)

## What happens when the Docker daemon does not answer?

The line fails after its tries, with what Docker said.

```text
$ skein run flows/greet.skein --input name=Ada --no-cache
...
         flows/greet.skein:3:3
         crashed: cannot tell whether the container 20261227-030506-46b1.1.run.3
         started: docker: Cannot connect to the Docker daemon. Is the docker
         daemon running?
...
         correct it, then run from this line: skein rerun 20261227-030506-46b1 --from 3
```

More: [what happens to a container](executors-docker.md#what-happens-to-a-container)

## How do I keep my runs in S3?

Name the address in `[store]` and bind a driver with the settings of the store.

```toml
# skein.toml
[store]
url = "s3://<your-bucket>/pet-shop"
binding = "storage"

[drivers.storage]
use = "skein_drivers_s3:S3Files"
```

The key comes from `SKEIN_DRIVERS__STORAGE__ACCESS_KEY_ID` and `SKEIN_DRIVERS__STORAGE__SECRET_ACCESS_KEY`. The endpoint and region are settings of the same binding.

```text
$ skein runs
state    run                   flow               started
passed   20261227-030517-a09a  flows/greet.skein  27 Dec 03:05
```

More: [the S3 store](stores-s3.md)

## Can I see a run from another machine?

Yes: a project with the same `[store]` and the same key reads it. From a second folder:

```text
$ skein show last
...
ok       line 3  name  value: "Ada"                                        0.8 s

passed   1 line in 0.9 s
         inputs: name
         returned value: "Ada"
```

More: [the S3 store](stores-s3.md)

## Why does my run stop with exit status 4 and "no such bucket"?

The store cannot be used, and Skein does not run what it cannot record. Check the bucket, the address and the key.

```text
$ skein run flows/greet.skein --input name=Ada
         cannot take the lock of the run in the store:
         s3://no-such-bucket/x/.skein-probe-...: no such bucket
...
[exit 4]
```

An address with no bucket, `s3:///pet-shop`, gives `C009` and `the URL of this store is s3://bucket/prefix`.

More: [errors of the store](stores-s3.md#errors)

## How do I send traces to my collector?

Choose the tracer `otlp` and give the address of the receiver.

```toml
# skein.toml
[tracing]
use = "otlp"
endpoint = "http://localhost:4318"
service_name = "pet-shop"
```

Headers, such as a key, come from `SKEIN_SERVICES__TRACING__HEADERS`, as `name=value` with commas between them.

More: [the tracer](tracing-otlp.md)

## My run passed but no trace arrived. Where is the error?

A run never fails for its trace; read `tracing.json` and `skein.log` in the run folder. With a receiver that is not there:

```text
$ cat .runs/*/tracing.json
{"seq": 0, "failed": 5, "unsent": 4, "error": "OtlpError: http://127.0.0.1:1/v1/traces: [Errno 61] Connection refused", "lost": 0, "lost_reason": null}
```

```text
2026-12-27T02:05:39.208326+00:00 WARNING the tracer otlp: 4 spans were not sent: OtlpError: http://127.0.0.1:1/v1/traces: [Errno 61] Connection refused
```

An address without `http://` is found only here too: `endpoint must be an address such as http://localhost:4318`.

More: [when it fails](tracing-otlp.md#when-it-fails)

## Is there an executor for Kubernetes?

No. These packages give containers on one machine, a store in S3 and traces over OTLP.

More: [roadmap of the core](https://github.com/iRavenIO/Skein/blob/main/docs/14-roadmap.md)
