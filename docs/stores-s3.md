# `s3`, a store

Package `skein-stores-s3`, import `skein_stores_s3`. It keeps the runs of a project in a bucket: AWS S3, or a compatible store, such as MinIO or RustFS. Engines and workers on different machines then share the runs, and a run does not depend on one disk.

It uses the client of the [`s3` driver](https://github.com/iRavenIO/skein-drivers/blob/main/docs/s3.md), so both take the same settings.

## Use it

```toml
# skein.toml
[store]
url = "s3://<your-bucket>/pet-shop"     # the bucket, and a prefix in it if you like
binding = "storage"                  # the binding with the settings

[drivers.storage]
use = "skein_drivers_s3:S3Files"
```

```yaml
# config/drivers/storage.yaml
endpoint_url: https://s3.example.org
region: us-east-1
addressing_style: path
```

The keys come from the environment: `SKEIN_DRIVERS__STORAGE__ACCESS_KEY_ID` and `SKEIN_DRIVERS__STORAGE__SECRET_ACCESS_KEY`. The bucket must be there; the store does not make it. A binding with the name `s3` is found without `binding`.

## Settings

Those of the binding. The store uses these:

| Setting | Meaning | Default |
|---|---|---|
| `endpoint_url` | the address of the store | empty: AWS |
| `region` | the region; some stores need `auto` or `us-east-1` | empty |
| `addressing_style` | `auto`, `path` or `virtual`; many private stores need `path` | `auto` |
| `checksums` | `when_required` or `when_supported` | `when_required` |
| `timeout_s` | seconds without an answer before a request gives up | 60 |
| `multipart_chunk_mb` | a file above this size, in MiB, is sent in parts of this size | 16 |
| `access_key_id`, `secret_access_key` | the key, a secret | |
| `session_token` | for temporary keys, with `use = "skein_drivers_s3:S3TemporaryFiles"` | |

The others belong to the driver and mean nothing here.

**Rights.** On the objects of the prefix the key needs `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` and `s3:AbortMultipartUpload`, and on the bucket `s3:ListBucket`. Without `s3:ListBucket`, AWS answers "access denied" for an object that is not there, and the run stops.

## The layout of the keys

The core chooses the keys ([core docs 09](https://github.com/iRavenIO/Skein/blob/main/docs/09-data-and-context.md), [16](https://github.com/iRavenIO/Skein/blob/main/docs/16-placement.md#3-the-run-store)). Below the prefix of the URL:

| Key | What it is |
|---|---|
| `<run id>/run.json`, `<run id>/steps/…` | the files of the run folder, under the same names |
| `<run id>/journal/00000001.jsonl`, … | the journal, in segments that are written once |
| `<run id>/engine.lock` | the engine that works on the run; removed when it ends |
| `once/<hash>.json`, `once/<hash>.files/…` | the records of `ONCE`, with their marks `lost` and `skipped` (Skein 0.10) |
| `snapshots/<hash>.tar` | the archive of the project, for workers elsewhere |
| `.skein-probe-<id>` | there for a moment, when the store is asked whether it is conditional |

Two projects may share a bucket when their prefixes differ. Nothing removes old runs. If you set a rule in the bucket that lets objects expire, leave out `once/`: without its records a thing is done again.

## Conditional, and not conditional

One engine at a time may work on a run, and one job may start a thing with `ONCE`. The store decides who is first with a conditional write: a `PUT` with `If-None-Match: *` is refused when the object exists. Not every store obeys this header, and some ignore it and do not say so.

So the store asks once for each root, when the answer is first needed: it writes a small object, writes it again with the condition, and removes it.

| The second write is | `conditional` | What it means |
|---|---|---|
| refused with 412 | `True` | only one of several writers succeeds |
| accepted, or answered with "not implemented" | `False` | the store looks whether the object is there and then writes it. Two writers at the same moment can both succeed |

With `False`, `skein run` warns that it cannot guarantee that only one engine works on a run. Then do not start or resume the same run in two places at once, and do not rely on `ONCE` between runs that overlap.

Any other answer to the probe, such as a refused key, is an error and not a guess. The probe shows that the store knows the condition. That the store also decides between two writers at the same moment is what the contract suite tests with eight threads.

## Errors

- A failure that may pass (429, 5xx, a lost connection, no answer in time) is tried again for up to 15 seconds, with longer and longer pauses. After that, and for every other failure, there is a `StoreError` that names the object and the reason; the run stops with exit status 4 and prints the reason, or the line fails, as the core decides.
- A request that waited longer than 15 seconds is not sent again. Set `timeout_s` lower to change that.
- A conditional write whose answer was lost is sent again. When the object is then there with exactly the bytes that were sent, it counts as written.
- A file in parts is there after its last part or not at all. An upload that fails removes its parts. An engine that is killed cannot do that: a rule of the bucket that aborts incomplete uploads after a day cleans up.

## Tried with

| Store | Contract suite | `conditional` |
|---|---|---|
| `moto`, the server of the tests | passes | `True` |
| the same without the condition | passes | `False` |
| MinIO | not run yet | |
| RustFS 1.0.7 (`rustfs/rustfs`, one node, in Docker), on 24 December 2026 with Core 0.9.1 | passes | `True` |
| AWS S3 | not run yet; its documentation has `If-None-Match` for `PutObject` | |

With RustFS the core's example `remote_store` ran too, with the engine beside the test and as a job, and a second folder with nothing in it showed the run and exported its file. By hand: a file of 40 MiB in three parts, a wrong key, and a bucket that is not there.

[The live test](../packages/stores-s3/tests/live/README.md) fills the other rows:

```console
SKEIN_S3_TEST_URL=http://localhost:9000 SKEIN_S3_TEST_KEY=… SKEIN_S3_TEST_SECRET=… \
  uv run pytest packages/stores-s3/tests/live -m live -q -rs
```

## Limits

- In a bucket that keeps versions, every renewal of the lock leaves an old version. Let old versions expire.
