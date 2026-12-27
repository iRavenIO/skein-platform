# The live test of `skein-stores-s3`

The store with a real S3. The other tests of the package use a server of their own.

| File | What it is |
|---|---|
| [test_s3_store.py](test_s3_store.py) | the core's `store_contract`, whether the store is conditional, and two runs of the core's [example `remote_store`](../remote_store/README.md): with the engine here, and as a job |

## Use it

```console
SKEIN_S3_TEST_URL=http://localhost:9000 SKEIN_S3_TEST_KEY=… SKEIN_S3_TEST_SECRET=… \
  uv run pytest packages/stores-s3/tests/live -m live -q -rs
```

| Variable | Meaning |
|---|---|
| `SKEIN_S3_TEST_URL` | the endpoint, and after it a bucket and a prefix if you like: `https://s3.example.org/bucket/tests`. Without a bucket the test makes one of its own and removes it |
| `SKEIN_S3_TEST_KEY`, `SKEIN_S3_TEST_SECRET` | the key. Take it from Vault into the environment of this one command |
| `SKEIN_S3_TEST_REGION` | `us-east-1` when it is not set |
| `SKEIN_S3_TEST_STYLE` | `path` when it is not set; `virtual` or `auto` for AWS |

Without the URL the tests are skipped and say so. Everything goes below a prefix `skein-live-<12 characters>`, which is empty at the end; if not, the test removes the rest and fails.

It prints `conditional = True` or `False`. Write the result into the table in [docs/stores-s3.md](../../../../docs/stores-s3.md#tried-with).

## Rules

Marked `live`, so `make check` leaves it out. `tests/test_live.py` runs it against the server of the tests, so that this file does not break unseen.

## A store for the test

RustFS in Docker, with a key that is made up for this container and data that goes with it:

```console
export RUSTFS_ACCESS_KEY=skein-test-key RUSTFS_SECRET_KEY=$(openssl rand -hex 16)
docker run --detach --name skein-test-s3 --tmpfs /data:mode=0777 --publish 127.0.0.1:47900:47900 \
  -e RUSTFS_ACCESS_KEY -e RUSTFS_SECRET_KEY -e RUSTFS_ADDRESS=:47900 rustfs/rustfs
SKEIN_S3_TEST_URL=http://127.0.0.1:47900 SKEIN_S3_TEST_KEY=$RUSTFS_ACCESS_KEY \
  SKEIN_S3_TEST_SECRET=$RUSTFS_SECRET_KEY uv run pytest packages/stores-s3/tests/live -m live -q -rs
docker rm --force --volumes skein-test-s3
```

## Not finished

It passed with RustFS 1.0.7. It has not run with MinIO or AWS S3.
