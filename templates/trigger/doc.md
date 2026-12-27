# `example`, a trigger writer

A trigger writer of Skein: it turns `START` lines into the configuration of a platform. The package is `skein-triggers-example`.

It accepts no line and writes no file until `accepts` and `write` are written.

## Use it

```console
skein trigger init
```

This command of [skein-tools](https://github.com/iRavenIO/skein-tools) asks each installed writer, and writes the files that it gives back. The writer has no settings.

## What it does

| Name | Meaning |
|---|---|
| `accepts` | whether the platform can express a start line |
| `write` | the files to write: path and content |
| `listen` | not used yet |

The shapes are the contract "Triggers" of the plan for 0.7.0; the core describes them in its docs [18](https://github.com/iRavenIO/Skein/blob/main/docs/18-interface-and-packages.md).

## Rules

- `write` gives the files back. It writes nothing to the disk itself.
- The same flows give the same files: no date, no absolute path.
