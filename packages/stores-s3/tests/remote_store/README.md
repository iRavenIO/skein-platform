# The core's example `remote_store`

A copy of [`examples/remote_store`](https://github.com/iRavenIO/Skein/tree/main/examples/remote_store) of the core, for [the live test](../live/README.md): an installed core has no examples. It has one line beside the engine, one on the executor `remote-test` that shares only the store, and a file that the run returns.

The files are the same as in the core. The live test writes the address of its bucket into its own copy of `skein.toml`, which is the only change that the example asks for with a real store.

When the example of the core changes, copy it again from a clone of Skein beside this repository:

```console
for f in skein.toml flows/count-words.skein steps/words.py data/poem.txt; do
  cp ../Core/examples/remote_store/$f packages/stores-s3/tests/remote_store/$f
done
```
