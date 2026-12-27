# `example`, a store

A run store of Skein for the scheme `example`: it moves the bytes of a run to another place. The package is `skein-stores-example`.

The objects are files in the folder that the URL names; the name of a file is its key in hexadecimal. Replace the methods of the root one by one.

## Settings

```toml
# skein.toml
[store]
url = "example:///srv/skein"
```

## What it does

| Name | Meaning |
|---|---|
| `open` | gives the root of a URL |
| `get`, `put`, `list`, `delete` | one object, or the keys under a prefix in order |
| `download`, `upload` | one large object, streamed |
| `conditional` | whether `put(..., if_absent=True)` is atomic |

The core describes the interface in its docs [18](https://github.com/iRavenIO/Skein/blob/main/docs/18-interface-and-packages.md#store-packages); `store_contract` of `skein.testing` tests it.

## Rules

- The store only moves bytes. The core owns the local folder and the order of the writes.
- `get` raises `KeyError` when there is no such object; `delete` does not. Any other failure is a `StoreError`, without a secret in its text.
- Say `conditional = True` only when two writers cannot both succeed.
