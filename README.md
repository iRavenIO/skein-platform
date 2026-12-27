<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo/skein-white.svg">
  <img src="docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-platform

Packages for [Skein](https://github.com/iRavenIO/Skein) that say where the jobs of a flow run, where its runs are kept and where its traces go.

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

ok       line 3  pick {input.name}                                         0.7 s

passed   1 line in 0.7 s
         returned value: "Ada"
         see it with: skein show 20261225-054452-20c2
```

## The files of this flow

The flow asks for a place with the tag `container`. The settings of the project say what that place is, here `box`, which is Docker:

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

The image needs the same version of Skein as the engine ([what the image needs](docs/executors-docker.md#the-image)). The output above was made with a stand-in for `docker` ([scripts/readme.py](scripts/README.md#readmepy)).

## Install

The first release on PyPI is being prepared. Until it is there, write the address behind the name, as in `uv add "skein-stores-s3 @ git+https://github.com/iRavenIO/skein-platform#subdirectory=packages/stores-s3"`.

A project adds only the packages that it uses:

```console
uv add skein-executors-docker     # or: pip install skein-executors-docker
uv add skein-stores-s3
uv add skein-tracing-otlp
```

## The packages

A package is chosen in the settings of a project; a flow never names it. The core has no network code and depends only on PyYAML, so what needs more is here, one package for each part.

| Package | Registers in | Depends on |
|---|---|---|
| [`skein-executors-docker`](packages/executors-docker/README.md) | `skein.executors`, type `docker` | the core, the `docker` or `podman` command |
| [`skein-stores-s3`](packages/stores-s3/README.md) | `skein.stores`, scheme `s3` | the core, `skein-drivers-s3` (its client) |
| [`skein-tracing-otlp`](packages/tracing-otlp/README.md) | `skein.tracers`, `otlp` | the core |

The repository has version 0.1.4: `skein-stores-s3` 0.1.4, the other two 0.1.3. They need Skein 0.9 or later, `skein-tracing-otlp` 0.9.1 or later; `skein-stores-s3` also needs `skein-drivers-s3` 0.1.1 or later.

There is no package for Kubernetes.

## Work on this repository

You need [uv](https://docs.astral.sh/uv/), which brings Python and the core.

```console
uv sync --all-extras
make check
```

`make check` checks style, types, tests, interface rules and wiki pages. It needs no network, no Docker and no cluster. To add a package, read [CONTRIBUTING.md](CONTRIBUTING.md).

## The directories

| Directory | What is in it |
|---|---|
| [packages/](packages/README.md) | the packages |
| [templates/](templates/README.md) | one small, working package for each kind; a new package starts as a copy |
| [scripts/](scripts/README.md) | `new.py`, which makes that copy, and `readme.py`, which writes the output on a page again |
| [tests/](tests/README.md) | checks of the whole repository |
| [docs/](docs/README.md) | the layout, the decisions, the logo, and one document for each package |
| [wiki/](wiki/Home.md) | one page for each package, written from the code by `skein docs` |

Short answers to common problems: [docs/questions.md](docs/questions.md).

What changed: [CHANGELOG.md](CHANGELOG.md).

## License

[Apache 2.0](LICENSE)
