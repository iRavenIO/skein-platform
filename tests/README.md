# tests/

Checks of the repository as a whole. The tests of a package are in `packages/<folder>/tests`.

| File | What it checks |
|---|---|
| [test_design.py](test_design.py) | the logo is the one of the design; no other picture, no font, no colour value; what a Mermaid diagram may have; no package and no script writes in a terminal past `skein.look` |
| [test_install_sources.py](test_install_sources.py) | every uv source is a member or a repository of `iRavenIO` on GitHub; the core and `skein-drivers-s3` come from `main` |
| [test_lock_file.py](test_lock_file.py) | `uv.lock` points only at public PyPI and `iRavenIO` repositories |
| [test_new_package.py](test_new_package.py) | `scripts/new.py` makes a package of each kind that passes its tests and `skein lint`; `make check` lints every package and template and compares the wiki with every package |
| [test_package_imports.py](test_package_imports.py) | no package imports another package of this repository |
| [test_readmes.py](test_readmes.py) | a README begins with the logo, the name, one sentence, a flow and its output; every package has the same headings; the flow runs, and the output on the page is the real one; `scripts/readme.py` writes an old output again |
| [test_versions.py](test_versions.py) | the version and the interface of each package, in its metadata, its module and `uv.lock`; what each asks of the core and of Drivers |
| [test_workflow.py](test_workflow.py) | the workflow starts by hand only and runs `make check` |

```console
uv run pytest tests -q
```

They use no network and run as part of `make check`. When something changes on purpose, change the test in the same commit; do not remove a check to make it pass.
