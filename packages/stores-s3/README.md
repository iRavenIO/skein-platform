<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/logo/skein-white.svg">
  <img src="../../docs/logo/skein-ink.svg" alt="Skein" width="168">
</picture>

# skein-stores-s3

A run store of Skein that keeps the runs of a project in an S3 bucket.

```skein
FLOW: Greet Ada

  WHEN pick {input.name}
    AS [name]
  RETURN {name.value}
```

```text
$ skein run flows/greet.skein --input name=Ada
flows/greet.skein  1 line

ok       line 3  pick {input.name}                                         0.8 s

passed   1 line in 0.9 s
         returned value: "Ada"
         see it with: skein show 20261225-055650-1911
# on another machine, with the same project and no runs
$ skein show 20261225-055650-1911
flows/greet.skein  run 20261225-055650-1911, 25 December, 05:56

ok       line 3  name  value: "Ada"                                        0.8 s

passed   1 line in 0.9 s
         inputs: name
         returned value: "Ada"
```

## The files of this flow

The flow does not name the store. The settings of the project name the bucket:

```toml
# skein.toml
[store]
url = "s3://<your-bucket>/hello"
binding = "storage"

[drivers.storage]
use = "skein_drivers_s3:S3Files"
```

Use the store when engines and workers on different machines share the runs, or when a run must not depend on one disk.

## Install

The package is needed on every machine that starts, runs or shows a run:

```console
uv add "skein-stores-s3 @ git+https://github.com/iRavenIO/skein-platform@0.1.3#subdirectory=packages/stores-s3"
```

You also need a bucket of AWS S3 or of a compatible store, and a key for it.

## Settings

The address of the store and the region are settings of the binding. The key comes from the environment, in `SKEIN_DRIVERS__STORAGE__ACCESS_KEY_ID` and `SKEIN_DRIVERS__STORAGE__SECRET_ACCESS_KEY`. All settings: [the table](../../docs/stores-s3.md#settings).

## Rules

- The store only moves bytes. The core owns the local folder, the keys and the order of the writes.
- `get` and `download` raise `KeyError` when there is no such object; `delete` does not. Any other failure is a `StoreError`, without a secret in its text.
- `open` sends no request: every worker that needs the store opens it.
- `conditional` is asked from the store, never assumed.

## What is here

| Path | What it is |
|---|---|
| [src/skein_stores_s3/](src/skein_stores_s3/README.md) | the code |
| [tests/](tests/README.md) | the tests, with an S3 server of their own |

It is registered as `s3` in the entry point group `skein.stores`. It depends on the core and on `skein-drivers-s3` 0.1.1 or later, whose client it uses, and on no other package of this repository.

## Test it

```console
uv run pytest packages/stores-s3 -q                          # two minutes, no network
uv run pytest packages/stores-s3/tests/live -m live -q -rs   # with a real store
uv run python scripts/readme.py packages/stores-s3           # the flow of this page
```

## Not finished

- It ran with RustFS, and not yet with MinIO or AWS S3. [The live test](tests/live/README.md) is written for that.

## Documents

[docs/stores-s3.md](../../docs/stores-s3.md) explains the store in full. [store-s3](../../wiki/store-s3.md) is its generated page.
