<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-executors-example

An executor of Skein that decides where a job runs.

```skein
FLOW: Greet from another place

  WHEN pick {input.name}
    AS [name]
    REQUIRES another place [far]
  RETURN {name.value}
```

```text
$ skein plan flows/greet.skein --input name=Ada
flows/greet.skein  inputs: name

line     sentence                name  step  runs on
line 3   WHEN pick {input.name}  name  Pick  far
         tags: far
         accepted, not enforced: far
line 6   RETURN {name.value}     -           local

ok       1 step, no problems
$ skein run flows/greet.skein --input name=Ada
flows/greet.skein  1 line

ok       line 3  pick {input.name}                                         0.2 s

passed   1 line in 0.2 s
         returned value: "Ada"
         see it with: skein show 20261225-054502-16f7
```

## The files of this flow

The flow asks for a place with the tag `far`. The settings of the project say what that place is:

```toml
# skein.toml
[executors]
order = ["local", "far"]

[executors.local]
type = "local"

[executors.far]
type = "example"
offers = ["far"]
```

A line without the tag runs beside the engine.

## Install

The package is needed where the engine runs:

```console
uv add skein-executors-example
```

## Settings

The executor has no options of its own yet.

## What it does

- A submitted job runs at most once. The executor never tries again by itself.
- When it cannot tell whether a job ran, the result has the reason `crashed`.
- No secret value is in an argument, a log or a file.

## Limits

- Each job is still a process on this machine, as with the core's `local`.

## Faults

An option under `options` is not read: add it to the executor first.

## What is here

| Path | What it is |
|---|---|
| [src/skein_executors_example/](https://github.com/iRavenIO/skein-platform/blob/main/packages/executors-example/src/skein_executors_example/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/executors-example/tests/README.md) | the tests, without network |

It is registered as `example` in the entry point group `skein.executors`. It depends on the core, and on no other package of this repository.

## Test it

```console
uv run pytest templates/executor -q                   # no network
uv run python scripts/readme.py templates/executor    # the flow of this page
```

## Documents

[docs/executors-example.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/executors-example.md) explains the executor in full. [executor-example](https://github.com/iRavenIO/skein-platform/blob/main/wiki/executor-example.md) is its generated page.
