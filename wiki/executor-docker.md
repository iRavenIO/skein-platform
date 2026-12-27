# Executor `docker`

Runs each job as a container of Docker or Podman, with the command of that name.

Package `skein-executors-docker` · group `skein.executors` · interface 1

## Notes

```toml
# skein.toml
[executors.box]
type = "docker"
offers = ["container"]
options = { image = "my-project:1", memory = "2g" }
```

A line with `REQUIRES a closed place [container]` then runs in a container of its own. All options, the settings of tags, what the image needs and what happens to a container: [docs/executors-docker.md](../docs/executors-docker.md).

The package is not on PyPI yet. [Install it from this repository](../README.md#install).

## Use

```toml
[executors.docker]
type = "docker"
```

Install: `uv add "skein-executors-docker @ git+https://github.com/iRavenIO/skein-platform#subdirectory=packages/executors-docker"`
