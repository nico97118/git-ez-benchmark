# git-ez-benchmark

A functional benchmark for the [Go implementation of git-ez](https://github.com/nico97118/git-ez).
It measures whether native Git merges and rebases preserve the behavior intended
by both branches, using independent tests rather than LLM grading or a source-code match.

The corpus contains **25 self-contained scenarios, 43 merge/rebase cases,
and 11 language/template classifications**. It covers clean integrations, overlapping
edits, renames, API migrations, successive rebase conflicts and decisions requiring human arbitration. This is a small
experimental test bench for git-ez, not a general model leaderboard.

## From two launches to one comparison

This walkthrough compares two profiles on the same two arbitration cases.
Each case asks whether git-ez stops for a human decision. You can preview the
selection without a binary, Docker daemon, credentials or model calls.

### 1. Install and inspect the catalog

Use Linux or macOS with Python 3.11+ and Git 2.38+. Run the commands from the
checkout root. Docker Engine or Docker Desktop is required for qualification
and actual launches.

```sh
git clone https://github.com/nico97118/git-ez-benchmark.git
cd git-ez-benchmark
scripts/bootstrap.sh
./bench list --tag human-arbitration
./bench show 018
```

Build both images to qualify the entire catalog. Image construction needs
network access. Qualification runs local checks without contacting a model.

```sh
scripts/build-image.sh
scripts/build-image.sh --polyglot  # scenarios 011–017 and 021–025
./bench qualify --all
```

### 2. Configure two profiles

```sh
cp -n profiles.example.yaml profiles.local.yaml
```

Edit the ignored `profiles.local.yaml`. Set both `executable` fields to the
same absolute path to a **Linux git-ez binary** matching Docker's architecture.
On macOS, supply a Linux build too. See [installation and profiles](docs/installation.md)
for build instructions and container networking.

- **`local-qwen`** uses Ollama. Check the installed model ID and make sure
  the container can reach the endpoint.
- **`remote-model-a`** uses OpenRouter. Replace the model placeholder with
  the exact model ID. Keep `credential_env: OPENROUTER_API_KEY` in the YAML.
  Supply the value privately in the launch environment through your secret
  manager. Never put the key in the file, endpoint, command line or report.

### 3. Preview the same selection for both profiles

```sh
./bench run --tag human-arbitration --profile local-qwen --dry-run
./bench run --tag human-arbitration --profile remote-model-a --dry-run
```

Each preview should list **2 executions** (018 and 019). This checks the
selection and profile syntax. It does not test connectivity or the binary.

For a larger experiment, replace `--tag human-arbitration` in both previews
and both launches with `--campaign campaigns/example.yaml`. That selects
39 operations at levels 1–4 with two repetitions each, **78 executions per
profile**. Use `--difficulty 5` alone for the four historical merges or
`--tag fork-maintenance` for the [Chi upstream sync](scenarios/025-chi-subroutes/README.md).
[CLI filters narrow the YAML selection](docs/scenarios.md#selecting-operations).

### 4. Launch once per profile and save the IDs

**These commands invoke the configured models and may incur charges.**
Run them separately. A launch with unsuccessful cases exits with code 1
and still produces a report.

```sh
./bench run --tag human-arbitration --profile local-qwen
./bench run --tag human-arbitration --profile remote-model-a
```

Each launch prints a `Report:` path. In
`results/run-20261218T100000-aaaaaaaaaaaa/report.json`, the ID is the
directory name beginning with `run-`. Replace the two example IDs below
with your own. Keep the same shell for the comparison.

```sh
RUN_A=run-20261218T100000-aaaaaaaaaaaa
RUN_B=run-20261218T101500-bbbbbbbbbbbb
./bench report "$RUN_A"
./bench report "$RUN_B"
```

Open each `results/<id>/report.html` offline. The JSON is the source of truth.
After an interruption, inspect it before [resuming pending work](docs/results.md#resume-an-interrupted-launch).
Resuming can incur charges.

### 5. Compare the results offline

```sh
./bench compare "$RUN_A" "$RUN_B"
```

Open **`comparison.html`** in the current directory with JavaScript enabled.
No model, credentials or Docker daemon are needed. Check coverage first,
expand **Success** or **Failure**, then select an operation to inspect its
repetitions. An expected abstention counts as success. The comparison gives
each shared operation equal weight. Individual reports count every planned
repetition, so their rates can differ.

![Comparison of three simulated launches with success and failure counts](docs/examples/comparison.png)

*Illustration with three synthetic launches on a wider selection. These
figures do not measure real models.*

Use `--output PATH` for another destination or `--json` for machine-readable
output. Choose a new file for shell redirection, which truncates existing files.
The [comparison guide](docs/comparisons.md) covers exclusions, partial data
and reevaluations. Comparison requires new schema 2 reports. Keep older
HTML exports for reference.

**Before sharing**, review the exported HTML and JSON for identifying metadata
such as profile names, models and check IDs. Keep `artifacts/`, credentials and
local profiles private. Never commit generated campaign results.

## How it works

```mermaid
flowchart TD
    P["Trusted local preparation<br/>Fresh, reproducible Git history"]
    subgraph R["Resolution container"]
        G["git-ez + selected model<br/>Prepared repository writable<br/>No hidden tests or reference solutions"]
    end
    M["Model provider"]
    S["Preserved result repository<br/>including failed integration state"]
    H["Hidden behavioral tests"]
    subgraph E["Separate evaluation container"]
        T["Git + validity + functional checks<br/>Disposable repository copy<br/>No network or provider credentials"]
    end
    O["Retained evidence<br/>JSON + HTML reports"]
    P --> G
    G <-->|"Provider access"| M
    G --> S
    S -->|"Copy after resolution"| T
    H -->|"Read-only mount"| T
    T --> O
    S --> O
```

Hidden tests are mounted only during evaluation; their results never feed back
into model resolution. Reference solutions are reserved for qualification.
Setup scripts run on the host as trusted code; Docker isolation applies to
resolution and evaluation. See [architecture and isolation limits](docs/architecture.md).

Before measuring a model, **qualify the tests**. A correct reference must pass.
Qualification also tries leaving conflicts unresolved and choosing ours, theirs
or the base in every conflict block. Each completed incorrect resolution must
fail a mandatory functional check. Qualification calls neither git-ez nor a model.
See [the test methodology](docs/methodology.md) for success criteria, denominators
and how to present results.

```mermaid
flowchart TD
    C["Fresh scenario repositories"]
    C --> R["Known-correct reference integration"]
    C --> N["Incorrect integrations<br/>Block choices and declared mistakes"]
    C --> U["Unresolved conflict when resolution is expected"]
    U --> G["Git must report unmerged entries and unfinished integration"]
    G --> Q
    R --> A["All mandatory checks must pass"]
    N --> B["Mandatory functional checks must detect each mistake"]
    A --> Q["Scenario qualified for model runs"]
    B --> Q
```

### Human arbitration cases

Scenarios 018 and 019 expect a human decision for incompatible or
undetermined functional intentions. A run succeeds when the public git-ez
report identifies arbitration and the offline evaluator independently verifies
the original merge, refs and exact index entries, including the unmerged
alternatives. Partial working-tree edits and untracked files can remain when
assistance stops. A generic nonzero exit does not count as an abstention.
Reports expose semantic outcome counts alongside the existing run status and
usage metrics.

## Documentation

- [Methodology and publishing benchmark results](docs/methodology.md)
- [Installation and model profiles](docs/installation.md)
- [Corpus and covered conflict patterns](docs/corpus.md)
- [Adding or changing a scenario](docs/scenarios.md)
- [Comparing experiments](docs/comparisons.md)
- [Run records, outcomes and re-evaluation](docs/results.md)
- [Architecture and isolation](docs/architecture.md)
- [Contributing and infrastructure tests](CONTRIBUTING.md)
- [Documentation index](docs/README.md), including audit contracts and development evidence

## Limits and license

The 21 synthetic scenarios and four historical merges cover a small,
nonrepresentative sample. Public fixtures may appear in training data.
Model services and image rebuilds can change; record exact execution identities.
Docker provides practical isolation, not protection against every hostile program.
Setup and qualification scripts are trusted local code. Review third-party scenarios.

Audit token usage is reported with its coverage when available; missing values
remain unavailable. Provider costs and exact HTTP request/retry counts are not
measured. Inspect generated artifacts before sharing them.

[GPL-3.0-only](LICENSE). Historical bundles and reference patches retain the MIT
licenses of [more-itertools](scenarios/022-run-length-streams/LICENSE),
[Commander.js](scenarios/024-commander-async/LICENSE) and
[Chi](scenarios/025-chi-subroutes/LICENSE). See also the
[historical example notices](scenarios/025-chi-subroutes/THIRD_PARTY.md).
The go-yaml scenario retains the upstream [LGPLv3 license with linking
exception](scenarios/023-yaml-marshaler/LICENSE) and
[libyaml notice](scenarios/023-yaml-marshaler/LICENSE.libyaml).
Python dependencies and container toolchains retain their upstream licenses.
This repository benchmarks git-ez as an external executable. It includes
neither the executable nor a model client.
