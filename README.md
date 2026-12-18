# git-ez-benchmark

A functional benchmark for the [Go implementation of git-ez](https://github.com/nico97118/git-ez-go).
It measures whether native Git merges and rebases preserve the behavior intended
by both branches, using independent tests rather than LLM grading or a source-code match.

The corpus contains **23 self-contained scenarios, 41 merge/rebase cases,
and 11 language/template classifications**. It covers clean integrations, overlapping
edits, renames, API migrations, successive rebase conflicts and decisions requiring human arbitration. This is a small
experimental test bench for git-ez, not a general model leaderboard.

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

Before measuring a model, **qualify the tests**: a correct reference must pass,
while declared incorrect resolutions must fail functional checks. Qualification
calls neither git-ez nor a model. See [the test methodology](docs/methodology.md)
for success criteria, denominators and how to present results.

```mermaid
flowchart TD
    C["Fresh scenario repositories"]
    C --> R["Known-correct reference integration"]
    C --> N["Declared incorrect integrations<br/>Native sides or targeted mistakes"]
    R --> A["All mandatory checks must pass"]
    N --> B["Mandatory functional checks must detect each mistake"]
    A --> Q["Scenario qualified for model runs"]
    B --> Q
```

## Get started without a model

Requires Python 3.11+, Git 2.38+ and Docker Engine/Desktop on Linux or macOS.
Run from a source checkout; keep the checkout to use its scenarios and schemas.

```sh
scripts/bootstrap.sh
./bench list
./bench show 004
scripts/build-image.sh
scripts/build-image.sh --polyglot  # required for scenarios 011–017
./bench qualify --all
```

Image construction needs network access. Qualification uses local fixtures and
installed toolchains, with no provider credentials or package downloads.
See [installation and troubleshooting](docs/installation.md).

## Run a benchmark

Provide a Linux git-ez binary matching Docker's architecture; a native macOS
binary cannot run in the container. Nothing downloads or replaces it automatically.

```sh
cp profiles.example.yaml profiles.local.yaml
# Edit executable paths, exact model IDs and settings in this ignored local file.
./bench run --campaign campaigns/example.yaml --profile local-qwen --dry-run
./bench run --tag human-arbitration --profile local-qwen --dry-run
# The next two commands invoke your configured model and may incur charges:
./bench run 004 --operation rebase --profile local-qwen
./bench run --campaign campaigns/example.yaml --profile local-qwen
# Use the launch ID printed by bench run.
./bench report RUN_ID
```

Use one `--profile` per launch. See [selection filters](docs/scenarios.md#selecting-operations)
and [campaign migration](docs/results.md) for YAML examples.

Use `./bench list --difficulty 5` for the two historical merges.
The example campaign selects levels 1–4 and plans **78 executions per profile** (39 cases × 2 repetitions).
The dry run requires no executable or model connection. Each launch writes
`results/<id>/report.json` and an offline `report.html`. Open the HTML directly or
regenerate it with `./bench report path/to/report.json`. Keep `artifacts/` private.
After an interruption, inspect the report first. [`./bench resume RUN_ID`](docs/results.md#resume-an-interrupted-launch)
can incur charges for cases that never started.

## Documentation

- [Methodology and publishing benchmark results](docs/methodology.md)
- [Installation and model profiles](docs/installation.md)
- [Corpus and covered conflict patterns](docs/corpus.md)
- [Adding or changing a scenario](docs/scenarios.md)
- [Reading reports side by side](docs/comparisons.md)
- [Run records, outcomes and re-evaluation](docs/results.md)
- [Architecture and isolation](docs/architecture.md)
- [Contributing and infrastructure tests](CONTRIBUTING.md)
- [Documentation index](docs/README.md), including audit contracts and development evidence

## Limits and license

The 21 synthetic scenarios and two historical merges cover a small,
nonrepresentative sample. Public fixtures may appear in training data.
Model services and image rebuilds can change; record exact execution identities.
Docker provides practical isolation, not protection against every hostile program.
Setup and qualification scripts are trusted local code. Review third-party scenarios.

Audit token usage is reported with its coverage when available; missing values
remain unavailable. Provider costs and exact HTTP request/retry counts are not
measured. Inspect generated artifacts before sharing them.

[GPL-3.0-only](LICENSE). Historical bundles and reference patches retain
[the upstream MIT license](scenarios/022-derangements-release/LICENSE). Python dependencies and container toolchains retain their
upstream licenses. This repository benchmarks git-ez as an external executable;
it does not include the executable or a model client.

### Human arbitration cases

Scenarios 018 and 019 expect a human decision for incompatible or
undetermined functional intentions. A run succeeds when the public git-ez
report identifies arbitration and the offline evaluator independently verifies
the original merge, refs and exact index entries, including the unmerged
alternatives. Partial working-tree edits and untracked files can remain when
assistance stops. A generic nonzero exit does not count as an abstention.
Reports expose semantic outcome counts alongside the existing run status and
usage metrics.

## Compare experiments

Use at least two independent launches. Mix local IDs and portable report paths.

```sh
./bench compare run-A ../another/report.json --json > comparison.json
```

Comparison reads schema 2 reports without Docker, the catalog or retained
repositories. Keep older exports for individual inspection. A reevaluation
represents its original launch, so choose just one of them per comparison.
Changing the model, binary or resolution settings is allowed. Inspect the
differences before attributing an effect to any single change.

Comparison JSON v1 lists experiments in input order. The same positions index
summary entries, operation samples and exclusion reasons. Operations must have
matching Git inputs, expectations and evaluation conditions, with at least one
completed repetition everywhere. Missing operations, unknown images, changed
identities and unfinished operations are explained separately. Empty overlap
is an error. Reclassification uses the newest report (then report ID).

Success is the mean of per-operation success rates. Technical failures count
as completed, interruptions affect coverage only. Divergences compare observed
proportions without significance claims. Diagnostic counts use failures of the
same kind as denominator. Usage totals include failures and separate partial
values. Efficiency averages successful observations within each operation,
then weights operations equally, using shared measured successes per metric.
P95 uses nearest rank. Reevaluations reuse original resolution usage and
measure evaluation time anew.
