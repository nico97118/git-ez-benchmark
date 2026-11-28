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
cp profiles.example.yaml profiles.local.yaml
# Edit executable paths and model settings in the ignored local profile file.
./bench list
./bench qualify --all                 # offline, no model calls
./bench campaign campaigns/example.yaml --dry-run
# The following commands explicitly invoke the selected model:
./bench run 004 --operation rebase --profile local-qwen
./bench campaign campaigns/example.yaml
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

Runs are stored under ignored `results/run-*/`; `repository/` remains inspectable
with native Git. Each evaluation creates a new `evaluations/evaluation-*/` record.
Campaigns reference run IDs and retain their complete planned matrix, including
missing executions. No automatic retry or publication occurs.

- [Architecture and isolation](docs/architecture.md)
- [Installation, provider profiles and troubleshooting](docs/installation.md)
- [Adding and qualifying scenarios](docs/scenarios.md)
- [Campaigns, results and comparisons](docs/results.md)
- [Implementation report and validation](docs/implementation-report.md)

Infrastructure tests require no real credentials or model server:

```sh
.venv/bin/python -m unittest discover -s tests -v
BENCH_DOCKER_TESTS=1 .venv/bin/python -m unittest discover -s tests -v
```

Docker is a practical local isolation boundary, not absolute protection against
adversarial code. Public scenarios can appear in model training data. Provider
error attribution and aggregate usage/cost metrics are currently unavailable
through a stable git-ez black-box contract; reports preserve this uncertainty.
See the guides for security and reproducibility limits.

GPL-3.0-only; see [LICENSE](LICENSE). Dependencies: PyYAML (MIT) for safe YAML
loading and jsonschema (MIT) for the public versioned validation contracts; other
orchestration uses Python's standard library. Exact resolved versions are in
`requirements.lock`. Container tools retain their upstream licenses.
