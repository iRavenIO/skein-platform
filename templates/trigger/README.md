<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-triggers-example

A trigger writer of Skein that turns `START` lines into the configuration of a platform.

```skein
FLOW: Greet Ada every morning

  START every day at 08:00
  WHEN pick {input.name}
    AS [name]
  RETURN {name.value}
```

```text
$ skein lint templates/trigger
ok       no problems in templates/trigger
```

## The files of this flow

The flow needs no other file. `skein lint` shows that the core can load the package.

## Install

The package is needed where someone writes the files of the platform:

```console
uv add skein-triggers-example
```

Then `skein trigger init` of [skein-tools](https://github.com/iRavenIO/skein-tools) asks each installed writer which `START` lines it accepts, and writes the files that it gives back.

## Settings

A trigger writer has no settings.

## What it does

- `write` gives the files back. It writes nothing to the disk itself.
- The same flows give the same files: no date, no absolute path.

## Limits

- It accepts no `START` line until `accepts` and `write` are written.

## Faults

`skein trigger init` writes no file for this writer until it accepts a line.

## What is here

| Path | What it is |
|---|---|
| [src/skein_triggers_example/](https://github.com/iRavenIO/skein-platform/blob/main/packages/triggers-example/src/skein_triggers_example/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/triggers-example/tests/README.md) | the tests, without network |

It is registered as `example` in the entry point group `skein.triggers`. It depends on the core, and on no other package of this repository.

## Test it

```console
uv run pytest templates/trigger -q                   # no network
uv run python scripts/readme.py templates/trigger    # the output of this page
```

## Documents

[docs/triggers-example.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/triggers-example.md) explains the writer in full. [trigger-example](https://github.com/iRavenIO/skein-platform/blob/main/wiki/trigger-example.md) is its generated page.
