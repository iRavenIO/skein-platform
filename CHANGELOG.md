# Changelog

A tag such as `0.1.3` is a version of the repository, with all its packages. The first public tag of this repository is `0.1.3`; older versions have no public tag. Since 0.1.2 a package gets a new version only when it changed itself, so its version can be lower than that of the repository. Each entry names the versions of the packages.

## Unreleased

- `skein-tracing-otlp`: **the name of a span now says what ran**, such as `poems`, `write`, `RUN Write one` or `model.complete`. The setting `span_names = "kind"` gives the old names `skein.run`, `skein.line` and so on. The kind is in `skein.kind`. The span of the run has `gen_ai.operation.name`, `gen_ai.agent.name` and `session.id`, a call of a model has `gen_ai.operation.name`, and a span that failed has `error.type`.
- `docs/tracing-otlp.md` says how to send to Saga of Odin.

## 0.1.6

The tags `0.1.4` and `0.1.5` were not published. This is the first version on PyPI: `skein-executors-docker` 0.1.3, `skein-stores-s3` 0.1.4 and `skein-tracing-otlp` 0.1.3.

- `skein-executors-docker`: a Docker daemon that is down no longer counts as a container that is gone. A job could be taken for crashed, or started twice. The 30 seconds of silence after which a job is given up begin anew when the engine did not ask in between.
- `skein-stores-s3`: a download that breaks off leaves no partial file. When the test object of `skein check` cannot be deleted, the check still gives its own answer.
- `skein-tracing-otlp`: the answer of a receiver that refuses the spans is closed.
- The page of each package lists every setting with its default, the limits, and the faults that people meet.
- `docs/questions.md` answers the questions that people ask.
- A version tag starts the tests on GitHub, and then publishes the packages.

## 0.1.3

The new design of the pages, and `skein-core`. No package changes what it does: `skein-stores-s3` 0.1.3, `skein-executors-docker` 0.1.2 and `skein-tracing-otlp` 0.1.2 have a new dependency only.

- The core is called `skein-core` now: the name `skein` on PyPI belongs to another project. The command and the import stay `skein`. A project that has `skein` in its dependencies replaces it with `skein-core`.
- Every package has its licence, its keywords and its addresses in its metadata.
- The logo of Skein is in `docs/logo/`. The README of the repository, of each package and of each template begins with it, then has the name, one sentence, a small flow and its real output.
- `tests/test_readmes.py` runs the flow of each of these pages and compares the output. `tests/test_design.py` refuses a colour value, a badge, another picture, a font, and a diagram with colours of its own.
- A package made by `scripts/new.py` gets a README in this form. The template of an executor offers the tag `far`.
- The wiki: each entry in `Home.md` is a whole sentence.
- `docs/layout.md` has a table in place of the drawn tree.
- The README of every package and template has the same headings in the same order, and its own install command.
- A diagram may use two classes, `main` and `part`. The five others are gone.
- `uv.lock` has the head of the core's `main`, version 0.10.0, with the new command line. No package changed for it. The outputs on the pages were made again; a run now says how each line ended. What the packages ask of the core stays.
- `scripts/readme.py` runs the flow of a README and writes its output into the page. It and `scripts/new.py` write through `skein.look`: a failure has three lines on the error stream. The exit statuses are the same.
- `skein-stores-s3`: `tests/test_once.py` shows that the store keeps the records of `ONCE` whose answer was lost or whose line was skipped, as a folder does.
- The wiki pages were made again: their line for installing now says to install from a clone.
- The S3 store passes the core's new case for records of `ONCE` that are `lost` or `skipped`.
- Each wiki page says how to install without PyPI: the core from a clone first.

## 0.1.2

On 24 December 2026: `skein-stores-s3` 0.1.2; `skein-executors-docker` and `skein-tracing-otlp` stay at 0.1.1. It is tagged and not published.

- `skein-stores-s3` asks for `skein-drivers-s3>=0.1.1`. Version 0.1.0 of the driver is built for interface 0, which Skein 0.9 does not load. The code of the store did not change.
- `uv.lock` has Core 0.9.2 and the packages of Drivers 0.4.0: `skein-drivers-s3` 0.1.1 and `skein-drivers-files` 0.3.1. No package uses what Core 0.9.2 added, so what they ask of the core stays.

## 0.1.1

On 24 December 2026, each package 0.1.1. It is tagged and not published.

- `skein-tracing-otlp` asks for `skein>=0.9.1,<2`. A batch that the receiver refuses for good (400, 413, 422) no longer stops the spans after it, and a run warns how many spans were lost and why, also when the receiver rejected a part of a batch. `otlp-rejected.jsonl` is gone; `tracing.json` has the count and the reason.
- `skein-tracing-otlp`: a call of a model that failed before the provider told any tokens has the `gen_ai.*` attributes, and its prompt is an event.
- The live tests of `skein-executors-docker` (Docker 29.10.1) and `skein-stores-s3` (RustFS 1.0.7) pass with Core 0.9.1. Nothing changed in the two packages.

## 0.1.0

The first version, on 24 December 2026: `skein-executors-docker`, `skein-stores-s3` and `skein-tracing-otlp`, each 0.1.0, for Skein 0.9. It is tagged and not published. The live tests with Docker and RustFS passed with Core 0.8.2 and were not run again with 0.9.0.

- The repository: the workspace, `make check`, a template for each kind of package, and `scripts/new.py`.
- Every package is built for interface 1 of the core and asks for `skein>=0.9,<2`. An older core does not load it.
- The templates for an executor, a store and a tracer pass the contract suites of the core. `make check` lints every package and every template, and compares the pages in `wiki/` with the packages.
- `skein-executors-docker`: each job is a container of Docker or Podman, with the project mounted, as a snapshot or in the image. The tags of a line can set `cpu`, `memory` and `gpus`. Its live test passes with Docker 29.10, which showed that the volumes of an image must be removed with its container; it has not run with Podman yet.
- `skein-stores-s3`: the runs of a project in an S3 bucket. It asks the store whether it has conditional writes. Its live test passes with RustFS 1.0.7, with the core's example `remote_store`; it has not run with MinIO or AWS yet.
- `skein-tracing-otlp`: the spans of a run as OTLP in JSON over HTTP, with the `gen_ai.*` attributes, the prompt and the answer for calls of a model. It has run only with the receiver of its tests, not with a collector or Langfuse yet.
