# The project of the tests

A bakery with one flow, [flows/bake.skein](flows/bake.skein). Its first line has `ONCE`, writes a file, and runs on the executor `remote-test` of the core, whose workers reach the run only through the store. The second line runs beside the engine and reads that file. The settings of the store come from the environment that [test_flow.py](../test_flow.py) sets.
