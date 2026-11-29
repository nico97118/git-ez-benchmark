# git-ez-benchmark

A standalone functional benchmark for the **Go implementation of git-ez**.
Python prepares native Git conflicts, Docker runs a selected Linux executable,
and independent hidden tests evaluate a disposable copy. No git-ez packages,
LLM client, database, service or LLM scoring are used.

Requires Python 3.11+, Git 2.38+, and Docker Engine/Desktop (Linux or macOS,
including Apple Silicon). Scenario preparation runs trusted local setup scripts;
resolution and evaluation run in separate containers.

```sh
scripts/bootstrap.sh
scripts/build-image.sh
scripts/build-image.sh --polyglot      # additional web/JVM/Go/PHP/C# toolchains
cp profiles.example.yaml profiles.local.yaml
# Edit executable paths and model settings in the ignored local profile file.
./bench list
./bench qualify --all                 # offline, no model calls
./bench campaign campaigns/example.yaml --dry-run
# The following commands explicitly invoke the selected model:
./bench run 004 --operation rebase --profile local-qwen
./bench campaign campaigns/example.yaml
./bench groups
./bench report CORPUS_PATH/GIT_EZ_GROUP # offline JSON + HTML comparison
./bench report RUN_ID --json
./bench evaluate RUN_ID               # offline re-evaluation, no model calls
```

Build or download a compatible **Linux** git-ez binary once; a native macOS
binary cannot run inside Docker. Nothing automatically builds or replaces it.
See [installation and profiles](docs/installation.md).

```sh
./bench show 004
./bench list --difficulty 2 --language python
./bench prepare 004 --operation rebase # explicitly non-isolated debugging
./bench reset 004 --operation rebase   # deletes/recreates only its managed workspace
./bench report CAMPAIGN_ID --group-by model
./bench compare CAMPAIGN_A CAMPAIGN_B
```

Results are grouped under ignored `results/corpus-*/git-ez-*/campaigns/` by
corpus reference and exact git-ez version/binary. Each campaign retains its plan
and native repositories. The group report compares every eligible model and
configuration, including different models accessed through OpenRouter. Missing
executions and all failure categories stay visible. Evaluation and audit records
remain append-only. No automatic retry or publication occurs.

- [Architecture and isolation](docs/architecture.md)
- [Installation, provider profiles and troubleshooting](docs/installation.md)
- [Scenario corpus: languages, difficulty and conflict patterns](docs/corpus.md)
- [Adding and qualifying scenarios](docs/scenarios.md)
- [Model comparisons, grouped storage and legacy migration](docs/comparisons.md)
- [Campaigns and result details](docs/results.md)
- [Audit metrics, coverage and historical reimport](docs/audit-observability.md)
- [First real model smoke campaign](docs/first-audit-campaign.md)
- [Grouped storage and comparison implementation report](docs/storage-comparison-report.md)
- [Audit integration report](docs/audit-integration-report.md)
- [Initial implementation report](docs/implementation-report.md)

Infrastructure tests require no real credentials or model server:

```sh
.venv/bin/python -m unittest discover -s tests -v
BENCH_DOCKER_TESTS=1 .venv/bin/python -m unittest discover -s tests -v
# With the optional image built, also verify its resolution isolation:
BENCH_DOCKER_TESTS=1 BENCH_POLYGLOT_TESTS=1 .venv/bin/python -m unittest discover -s tests -v
```

Docker is a practical local isolation boundary, not absolute protection against
adversarial code. Public scenarios can appear in model training data. The public git-ez audit v1 supplies structured failure attribution, invocation
counters and field-specific token coverage when an audit exists. Costs and exact
HTTP request/provider-retry counts remain unavailable; missing audits stay
unavailable rather than becoming zeros.
See the guides for security and reproducibility limits.

GPL-3.0-only; see [LICENSE](LICENSE). Dependencies: PyYAML (MIT) for safe YAML
loading and jsonschema (MIT) for the public versioned validation contracts; other
orchestration uses Python's standard library. Exact resolved versions are in
`requirements.lock`. Container tools retain their upstream licenses.
