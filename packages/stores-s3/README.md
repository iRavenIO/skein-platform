<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-white.svg">
  <img src="https://raw.githubusercontent.com/iRavenIO/skein-platform/main/docs/logo/skein-ink.svg" alt="Skein" width="168">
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
uv add skein-stores-s3
```

or `pip install skein-stores-s3`. You also need a bucket of AWS S3 or of a compatible store, and a key for it.

## Settings

The store takes the settings of the binding that `[store]` names.

| Setting | Meaning | Default |
|---|---|---|
| `endpoint_url` | the address of the store | empty: AWS |
| `region` | the region; some stores need `auto` or `us-east-1` | empty |
| `addressing_style` | `auto`, `path` or `virtual`; many private stores need `path` | `auto` |
| `checksums` | `when_required` or `when_supported` | `when_required` |
| `timeout_s` | seconds without an answer before a request gives up | 60 |
| `multipart_chunk_mb` | a file above this size, in MiB, is sent in parts of this size | 16 |
| `access_key_id`, `secret_access_key` | the key, a secret | none |
| `session_token` | for temporary keys, with `use = "skein_drivers_s3:S3TemporaryFiles"` | none |

The key comes from the environment, in `SKEIN_DRIVERS__STORAGE__ACCESS_KEY_ID` and `SKEIN_DRIVERS__STORAGE__SECRET_ACCESS_KEY`, where `STORAGE` is the name of the binding.

## What it does

| Name | What happens |
|---|---|
| `open` | gives the root of `s3://bucket/prefix`; it sends no request |
| `get`, `put`, `list`, `delete` | one object, or the keys under a prefix in order |
| `download`, `upload` | one large object, streamed, in parts above `multipart_chunk_mb` |
| `conditional` | asks the store once whether it obeys `If-None-Match: *` |

`get` and `download` raise `KeyError` when there is no such object; `delete` does not. Any other failure is a `StoreError` without a secret in its text. A failure that may pass is tried again for up to 15 s.

## Limits

- With a store that does not know the condition, two writers at the same moment can both succeed. Do not start or resume one run in two places at once.
- Nothing removes old runs. A rule that lets objects expire must leave out `once/`.
- It has been run with RustFS, and not with MinIO or AWS S3.

## Faults

| Message or sign | What to do |
|---|---|
| `the URL of this store is s3://bucket/prefix` | correct `url` in `[store]` |
| `the S3 settings are wrong: …` | correct the setting that the message names |
| "access denied" for an object that is not there | give the key `s3:ListBucket` on the bucket |
| `skein run` warns that it cannot guarantee one engine for a run | the store has no conditional writes: see Limits |
| the store stops a run with exit status 4 | read the object and the reason in the message: address, key, bucket |

## What is here

| Path | What it is |
|---|---|
| [src/skein_stores_s3/](https://github.com/iRavenIO/skein-platform/blob/main/packages/stores-s3/src/skein_stores_s3/README.md) | the code |
| [tests/](https://github.com/iRavenIO/skein-platform/blob/main/packages/stores-s3/tests/README.md) | the tests, with an S3 server of their own |

It is registered as `s3` in the entry point group `skein.stores`. It depends on the core and on `skein-drivers-s3` 0.1.1 or later, whose client it uses.

## Test it

In a clone of the repository:

```console
uv run pytest packages/stores-s3 -q                          # no network
uv run pytest packages/stores-s3/tests/live -m live -q -rs   # with a real store
uv run python scripts/readme.py packages/stores-s3           # the flow of this page
```

## Documents

[docs/stores-s3.md](https://github.com/iRavenIO/skein-platform/blob/main/docs/stores-s3.md) explains the store: the rights a key needs, the keys in the bucket, errors. [store-s3](https://github.com/iRavenIO/skein-platform/blob/main/wiki/store-s3.md) is its generated page.
