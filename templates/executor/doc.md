# `example`, an executor

An executor of Skein: it decides where a job runs. The package is `skein-executors-example`.

Each job is a process on this machine, as with the core's `local`. Replace the methods one by one.

## Settings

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

## What it does

| Name | Meaning |
|---|---|
| `prepare` | learns about the run before its first job |
| `submit` | starts a job, at most once, and gives a handle |
| `wait`, `wait_any` | the result of a job, the first result of several |
| `logs`, `cancel` | the job's log, and its end |
| `find` | a job that still runs, after the engine started again |

The core describes the interface in its docs [07](https://github.com/iRavenIO/Skein/blob/main/docs/07-executors.md) and [16](https://github.com/iRavenIO/Skein/blob/main/docs/16-placement.md); `executor_contract` of `skein.testing` tests it.

## Rules

- A submitted job runs at most once. The executor never tries again by itself.
- When it cannot tell whether a job ran, the result has the reason `crashed`.
- No secret value is in an argument, a log or a file.
