<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-stores-example

A run store of Skein for the scheme `example` that moves the bytes of a run to another place.

```skein
FLOW: Greet Ada

  WHEN pick {input.name}
    AS [name]
  RETURN {name.value}
```

```text
$ skein run flows/greet.skein --input name=Ada
flows/greet.skein  1 line

ok       line 3  pick {input.name}                                         0.9 s

passed   1 line in 0.9 s
         returned value: "Ada"
         see it with: skein show 20261225-055713-05d7
# on another machine, with the same project and no runs
$ skein show 20261225-055713-05d7
flows/greet.skein  run 20261225-055713-05d7, 25 December, 05:57

ok       line 3  name  value: "Ada"                                        0.9 s

passed   1 line in 0.9 s
         inputs: name
         returned value: "Ada"
```

## The files of this flow

The flow does not name the store. The settings of the project name the place:

```toml
# skein.toml
[store]
url = "example:///srv/skein"
```

## Install

The package is needed on every machine that starts, runs or shows a run:

```console
uv add skein-stores-example
```

## Settings

The store has no settings yet. The URL says everything.

## What it does

- The store only moves bytes. The core owns the local folder and the order of the writes.
- `get` raises `KeyError` when there is no such object; `delete` does not. Any other failure is a `StoreError`, without a secret in its text.
- Say `conditional = True` only when two writers cannot both succeed.

## Limits

- The objects are files in a folder, so another machine must see the same folder.

## Faults

A `StoreError` names the object and the reason: check that the folder of the URL can be written.

## What is here

| Path | What it is |
|---|---|
| [src/skein_stores_example/](https://github.com/iRavenIO/skein-platform/blob/main/packages/stores-example/src/skein_stores_example/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/stores-example/tests/README.md) | the tests, without network |

It is registered as `example` in the entry point group `skein.stores`. It depends on the core, and on no other package of this repository.

## Test it

```console
uv run pytest templates/store -q                   # no network
uv run python scripts/readme.py templates/store    # the flow of this page
```

## Documents

[docs/stores-example.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/stores-example.md) explains the store in full. [store-example](https://github.com/iRavenIO/skein-platform/blob/main/wiki/store-example.md) is its generated page.
