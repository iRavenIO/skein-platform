```toml
# skein.toml
[executors.box]
type = "docker"
offers = ["container"]
options = { image = "my-project:1", memory = "2g" }
```

A line with `REQUIRES a closed place [container]` then runs in a container of its own. All options, the settings of tags, what the image needs and what happens to a container: [docs/executors-docker.md](../docs/executors-docker.md).

The package is not on PyPI yet. [Install it from this repository](../README.md#install).
