# docs/

The written specification of this repository. What the core expects of a package is in the [core's documents](https://github.com/iRavenIO/Skein/tree/main/docs) 07, 09, 16, 17 and 18.

| File | What it is |
|---|---|
| [layout.md](layout.md) | the layout, where dependencies come from, the rules, the checks |
| [executors-docker.md](executors-docker.md) | the executor for Docker and Podman: options, the image, secrets, what happens to a container |
| [stores-s3.md](stores-s3.md) | the store for S3: settings, the keys, stores without conditional writes, errors |
| [tracing-otlp.md](tracing-otlp.md) | the tracer for OpenTelemetry: settings, Langfuse, what is sent, what happens when it fails |
| [questions.md](questions.md) | questions and short answers about the packages |
| [logo/](logo/README.md) | the logo, for a light and for a dark ground |
| [DECISIONS.md](DECISIONS.md) | decisions about the packages: question and decision |

`scripts/new.py` adds one document for each package, named like its folder: `docs/stores-gcs.md` for `packages/stores-gcs`.

The pages in [wiki/](../wiki/Home.md) are written from the code by `skein docs`, not from these files.

If the code and a document disagree, the code is wrong, or the decision goes in `DECISIONS.md`. No document holds a secret.
