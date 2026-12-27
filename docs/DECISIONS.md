# Decisions

Why the packages behave as they do.

| Question | Decision |
|---|---|
| How are the folders in `packages/` named? | `<family>-<name>`: `stores-s3`, `executors-docker`, `executors-kubernetes`, `tracing-otlp`. The documents have the same names, the distribution is `skein-` plus the folder, and a store and an executor may have the same name. |
| What is a package of kind `trigger` called? | `skein-triggers-<name>`, after the entry point group. The writer `kubernetes-cronjob` goes in `skein-executors-kubernetes`. |
| One template or four? | Four, `templates/<kind>`, because each kind has other methods. A template is a small package that works: the executor runs processes, the store keeps files in a folder, the tracer writes a file. The trigger writer accepts nothing: the fields of a start line are the core's. |
| How does `mypy` find the modules of a package? | Each package is checked on its own with `MYPYPATH=<folder>/src`. `pyproject.toml` keeps no list of packages for it. |
| How does a new package get into the workspace? | `scripts/new.py` adds it to the group `dev` and to the uv sources, at a marked line. `uv sync --all-extras` then installs it with its entry point. |
| What is linted? | Every package and every template. A new package must have no problem. |
| How does the store template pass `store_contract` on a disk that takes `b` and `B` for one name? | The name of a file is the key in hexadecimal, in pieces of 200 characters. The files cannot be read by eye; the template only shows the methods. |
| At which paths does a container see the project and the runs? | At the same ones as the engine. A path in a message or a log is then right on both sides. |
| "`image`: nothing mounted", but the core also allows `project = "image"` with `store = "direct"`. | Then the folder of the runs is mounted, and nothing else: `direct` means that the worker sees it. |
| Who owns the files that a container writes into a shared folder? | The user of the engine: `--user <uid>:<gid>`, with Podman `--userns keep-id`. The files of a run can be read by their owner only, so a container of root would leave results that the engine cannot read. |
| Which arguments have values? | None of `-e`. Every variable goes by name, not only the secrets, so no list has to say which is which. |
| A job names `PATH`, `HOME`, `TMPDIR` or `PYTHONPATH`. | They are not passed. Those of the engine's machine would hide the programs of the image. |
| `run` failed. Did the job start? | `inspect` says it: a container of this job that started is waited for; one that never started is removed and the job has the reason `error`; when `inspect` fails too, the reason is `crashed`. |
| A resume runs an attempt again, and the old container still has the name. | The label `skein.job` has the folder of the job, which differs. The old container is removed. One without our label is left alone, and the job fails with that reason. |
| `find` and a container that ended while no engine looked. | `find` gives it, and `wait` says how it ended. `None` would make the engine call it `interrupted`, or run it again, although its result may have arrived a moment later. |
| `find` and a command that does not answer. | An error that stops the resume. `None` would mean "it does not run". |
| How long may the command be silent while a job runs? | 30 s. Then the job has the reason `crashed`, and the message names the container. |
| `[executors.<name>.secrets]` for this type. | Refused. The values come from the engine's environment, and the table would suggest another place. |
| `memory = "16Gi"`, as docs/16 of the core writes it. | Becomes `16g`, which is the same number of bytes for Docker. |
| Which flow is "the core's sample flow"? | `examples/tickets` of the core, the one with a line that `REQUIRES [container]`. The tests have a copy: an installed core has no examples. |
| `snapshot` and `image` need a store that the engine and a container reach, and there is no S3 store yet. | The live test brings a small one: an HTTP server in a container, and a plugin that takes the first address that answers. So the test needs nothing but Docker or Podman. |
| Which `skein` is in the image of the live test? | A copy of the installed one, so that both sides have the same version. Only PyYAML comes from PyPI. |
| How long is a failed request tried again? The client sends each request once, and the core does not repeat a request to a store. | For 15 s, with pauses that double from 0.2 s, and only for what may pass: the kinds `rate_limit`, `timeout` and `unavailable`, and AWS's 409 for two conditional writes at one moment. Otherwise one 503 would end a run. 15 s is well below the 60 s after which another engine may take the lock. |
| A conditional put failed, was sent again and finds an object. Whose is it? | Ours when it has exactly our bytes: segments, locks and records of `ONCE` name the run or the engine and the time. The core compares the journal and the lock the same way. |
| What does `put(…, if_absent=True)` do in a store without the condition? | It looks whether the object is there, and then writes. The contract allows to ignore the condition, but this finds another engine in most cases. |
| When is `conditional` found? | At its first use. `open` sends no request, because each worker opens the store and most never ask. |
| Which answers to the probe mean "not conditional"? | A second put that is accepted, and the refusals `NotImplemented`, `InvalidArgument` and `InvalidRequest`. Any other failure is an error: a wrong guess would switch off the protection of a run. |
| Which size sends a file in parts? | `multipart_chunk_mb` of the binding, 16 by default, as in the driver. A setting of its own would say the same thing twice. |
| Where do the tests get their S3? | `moto` as a server in the test process, which is what Drivers uses, behind a lock. `moto` alone does not decide between two writers at one moment, and the lock is also the place for faults and for buckets without the condition. |
| What is in `SKEIN_S3_TEST_URL`? | The endpoint, and after it a bucket and a prefix if they are given. A MinIO that was just started has no bucket, so without one the test makes its own; RustFS on the cluster gives a bucket or a prefix. The key has variables of its own, because a URL ends up in logs. |
| What may `[executors.<name>.tags.<tag>]` set for `docker`? | `cpu`, `memory` and `gpus`, Any other key, and a wrong value, is `R005` before the run, with the name of the tag. The rest stays with the instance: `command` and `network` decide how a job is found and reached, and a second image is a second instance. |
| A job without `settings`. | It runs with the `options` of its instance, as docs/07 of the core says. |
| Which image does the live test use? | That of a project, made by `skein image build`, when `SKEIN_DOCKER_LIVE_PROJECT` names it; else its own, as before. On top come only the store of the test and the project of the tickets. The contract suite runs in a second image without `SKEIN_LOCK_HASH`: its projects have no `uv.lock`, and a worker rightly refuses those. The flow of the tickets keeps the hash and has the `uv.lock`. |
| How are the containers of a live test told from others on the machine? | Everything has a name that starts with `skein-test-`. The name of a job's container comes from its id, so the test puts the prefix in front of what `container_name` gives. The executor itself does not change. |
| An image with `VOLUME` gives each container a volume without a name, and `rm --force` leaves it. | The executor removes with `--volumes`. That takes only volumes without a name; a volume with a name stays. |
| Where does the live test get the example `remote_store` from? | From a copy in `tests/remote_store`, byte for byte: an installed core has no examples. The test puts the address of the store into its own copy of `skein.toml`, the one change that the example asks for.  |
| What shows that a run does not depend on one machine? | After the run, a second folder with the project and no runs shows it and exports its file. |
| `docker` on the instance of `--on`: should the engine's container get the command and the socket of Docker? | No. The socket gives a container all rights on the machine. The document says which lines work and what to do with the others. |
| Which core does a package ask for? | `skein>=0.9,<2`, packages and templates alike: the first core with interface 1. |
| Does `make check` run `skein docs`? | Yes, with `--check`, for the packages. The core writes pages for all four kinds now. The pages are in `wiki/`; an example and the link to the document stand in `<page>.extra.md`. |
| Which template uses which suite of the core? | The tracer template now uses `tracer_contract`, and `path` is a setting in its `Config`: the core refuses a setting that is not declared. The trigger template stays without `trigger_contract`: the suite needs a line that the writer accepts, and the template accepts none on purpose, since what a platform can do is the content of the package. A new package adds the suite with its first accepted line. |
| What is the name of the class? | `Otlp`, as the core's docs/18 writes it for this package. |
| What is the name of a span? The core gives names such as `model.complete`, OpenTelemetry users expect `skein.run`, `skein.call` and so on. | `skein.run`, `skein.call` and so on, which are few, so a backend can group by them. The name of the core is the attribute `skein.name`. |
| Which address does `endpoint` hold? | That of the receiver, as in `OTEL_EXPORTER_OTLP_ENDPOINT`: `/v1/traces` is added. An address that ends with it is taken as it is. A user, a query or a fragment is refused: a key there would stand in errors and in `skein config`. |
| `headers` is one secret, and a secret is a text. | The form of `OTEL_EXPORTER_OTLP_HEADERS`. The core masks only the whole text, so the tracer itself takes the single values out of its errors. |
| How long is `timeout` by default? | 5 s. The core tries for 8 s after the end of a run, and stops the exporter after 10 s. |
| A redirect. | An error. Following it would send the headers, and with them the key, to another host. |
| Which calls are those of a model? The core gives `skein.contract` only for a fake. | A call whose contract is a class named `Model`, or that told its tokens. The second rule also takes a decision model, which is right for the `gen_ai.*` names. |
| What is `gen_ai.system`? No span says it. | The setting `profile`, or else the class of the driver without `Model`: `OpenAIModel` is `openai`. A class that does not say it gives none. |
| Which events hold the prompt and the answer? | `gen_ai.content.prompt` and `gen_ai.content.completion`. The two are then not attributes too, since each can have 64 KiB. |
| Attributes that hold a table or a mixed list. | Their JSON text. OTLP has a type for them, but an attribute of a span is a simple value or a list of one type for most backends. |
| The receiver took a request and rejected spans of it. | No exception, because OTLP forbids to send the request again. A line in `otlp-rejected.jsonl` in the run folder says how many and why.  |
| A status such as 400, which OTLP does not repeat either. | An exception, as for every failure: the core does the repeating, and the warning of the run then shows the reason. |
| Which calls are those of a model? The core names the contract of every call now. | The two rules stay. The contract finds a call that failed before it told any tokens; the tokens find the calls of a decision service, whose contract is another one. |
| Which answers mean that a batch is lost for good? | 400, 413 and 422: they speak about the batch, so the next batch can pass. OTLP also forbids to repeat 401, 403, 404 or 500, but those speak about the key, the address or the receiver. They stay failures: each batch would be lost the same way, and the warning "not sent" with the reason is the right one.  |
| Is a refused batch sent again in halves, to save its good spans? | No. The core gives at most 100 spans at once, and after the end of a run there are 8 s for everything. The document says what to set when a batch is too large. |
| `otlp-rejected.jsonl`. | Gone. The core keeps the count and the reason in `tracing.json` and warns, so the file would say the same thing twice. |
| One export with several requests, of which one is lost and a later one fails. | The failure counts, so all come again. With the core this cannot happen: its batches have 100 spans, a request has up to 500. |
| What does the check of the design read? | Every file that git knows or would add, but not `uv.lock`, which has only hashes. An `<img>` in a piece of code is text, so it is allowed there; a colour value is not. |
| Do the logo files need the design folder to be checked? | No. Their SHA-256 is in the test. When the design folder is beside the repository, they are also compared byte for byte. |
| Where does the name of a package stand, when a page begins with the logo and then one sentence? | Between the two, as the title: a page needs one, also for a screen reader. |
| Which flow is on the pages? | One line with `pick`, a step of the core, so no page needs a step of its own to be tried. The same flow is on every page; the settings differ. |
| What is "a real output" without Docker? | That of the real command `skein`, with the stand-in for `docker` of the tests. The test runs it again each time. The id of the run and the seconds may differ, and the folder of the project is written as `/tmp/hello`. |
| What is the output of a store, and of a tracer? | The run, and then what proves the package: `skein show` from a second folder that has no runs, and `tracing.json`, which counts the spans that did not arrive. |
| Do the README files of the templates have the logo? | Yes. They become the README of a package, and the path to the logo is the same from `templates/<kind>` and from `packages/<folder>`. |
| How does the test run a template that is not installed? | It puts the code and a metadata folder with the entry point on the import path, which is all that the core looks at. |
| Which tag does the executor template offer? | `far`, not `container`: it runs processes, and `container` would say something untrue. |
| What is the output of the trigger writer template? It accepts no `START` line, and `skein trigger init` is in Tools. | That of `skein lint`, which loads the package. The flow of the page is checked with `skein check`. |
| The tree of folders in `docs/layout.md` was drawn with text characters. A diagram or a table? | A table. Each path has a sentence, which a Mermaid diagram would cut or lose, and at 360 px a table wraps where the drawing had to scroll. |
| No page has a Mermaid diagram. Is one added? | No. No page explained a structure that needs one. The test holds the rules for the first one. |
| Which name has a code block with a flow? | `skein` everywhere, as in the README files. Two blocks in `docs/executors-docker.md` had `gherkin`. |
| Where is the code that runs the flow of a README? The script that writes the output and the test that compares it both need it. | In `scripts/readme.py`. The test imports it, so the two cannot differ. The stand-ins stay in the tests of each package. |
| The pages show the lines that a program gets, not those that a person sees in a terminal. | They stay so. That output is the same in every width and every version, and a test can compare it. The look in a terminal is shown in the documents of the core. |
| Does a package need Core 0.10? | No. All packages keep their lower limits: no code uses what is new, and the suite passes. The S3 store holds the records of `ONCE` as bytes, and the core reads and writes the marks in them. |
| The core's `store_contract` has no case for the records of `ONCE`. How are `lost` and `skipped` tested? | With whole runs, once in a folder and once in the bucket, whose records must be equal. The test uses only the public functions of the core. |
