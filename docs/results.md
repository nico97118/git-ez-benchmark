# Campaigns, reports and results

Each campaign produces a portable `report.json` and an offline `report.html`.
Run `./bench report /path/to/report.json` to recreate the HTML from that file alone.

See [grouped storage and model comparisons](comparisons.md) for the current
layout, automatic N-model report and legacy migration commands.

Use `bench run` with exactly one `--profile`. To migrate a campaign, set
`schema_version: 2`, remove its `profiles` list and replace `bench campaign FILE`
with `bench run --campaign FILE --profile NAME` for each profile. The profile
file itself is unchanged. See [selection criteria](scenarios.md#selecting-operations).

Without a campaign, a positional scenario selects exactly one operation ID (default `merge`).
With filters or a campaign, `--operation` selects by Git type.
Use `--id` to select all supported operations for one or more scenarios.
A run requires a scenario, filter or campaign. The example plans 70 executions.
The exit code is 0 for a valid preview or an entirely successful campaign,
1 for a campaign with unsuccessful runs, and 2 for invalid input or failed
preflight. Preflight ends before campaign allocation, including for a single case.

```sh
./bench run --campaign campaigns/example.yaml --profile local-qwen --dry-run
./bench run --campaign campaigns/example.yaml --profile local-qwen --max-executions 100
```

Dry run prints the complete matrix and count without invoking git-ez, Docker or
an LLM. Actual launches print the same plan before starting. The default safety
maximum is 100 executions; the file or CLI may explicitly change it. Timeout
precedence is campaign override, profile timeout, scenario resolution timeout,
then 300 seconds. There are no automatic orchestration retries. Native git-ez
repair/retry settings remain part of the profile, and all command duration is
counted. Seeds/options are recorded but are not determinism guarantees. Monetary
caps are not offered because provider costs are not reliably available.

Each campaign stores its complete public definition, selected profile, expanded
matrix and run links in `campaign.json`, then a `summary.json` snapshot at completion. `report` recomputes the latest
evaluation state; the original snapshot is retained.
The matrix is persisted before execution. Ctrl-C may leave missing matrix slots;
they remain explicit denominator entries. Runs live inside their campaign under the corpus/git-ez group. A shared safe
lookup resolves their IDs for the same inspection and re-evaluation commands.
The matrix and run links are published before each execution, preserving
interrupted and missing slots.

A run contains:

- `metadata.json`: original scenario/operation/profile, image/executable identity,
  initial state including native local Git configuration/version, engine/content
  fingerprints and the original outcome. Executable content is not
  copied; retain original binaries separately by hash for replay.
- `resolution.json`, `stdout.log`, `stderr.log`: timestamps, wall time, exit,
  timeout, redacted native argv/logs, cleanup status, public audit observations
  and field-specific metric coverage.
- `git-state-before.json`, `git-state-after.json`, `resolution.diff`: native state
  and tracked diff against initial HEAD. The full `repository/` also preserves
  untracked files, history, worktree and interrupted operation state.
- `journals/`: available conventional `.git/ez` / `.git/git-ez` evidence, sanitized.
- `evaluations/evaluation-*/evaluation.json`: immutable independent check results,
  diagnostics, execution stderr, image identity, hidden content/engine/contract
  fingerprints and status. `latest-evaluation.json` identifies the latest record.
- `error.json` where preparation/container/executable infrastructure failed.

All generated outputs are ignored. IDs combine UTC time and random suffixes;
new directories must not already exist. Re-evaluation appends a new record, never
invokes git-ez or a model, never overwrites prior checks and never modifies the
persisted repository. It uses the current scenario tests and explicit original
operation/initial state. Changed evaluation/scenario fingerprints are shown.
The original resolution evidence remains identifiable. Reports calculate status
using the latest evaluation, while metadata retains the resolution-phase state.

```sh
./bench evaluate RUN_ID
./bench report RUN_ID
./bench report CAMPAIGN_ID --json
./bench report CAMPAIGN_ID --group-by operation
./bench compare CAMPAIGN_A CAMPAIGN_B
# Manual inspection: use the run directory printed by the report.
# Avoid enabling model-written hooks/config in host tools.
git -c core.fsmonitor=false -c core.hooksPath=/dev/null -C RUN_DIRECTORY/repository status
```

Statuses: SUCCESS requires native command success plus every mandatory Git,
validity and functional check. RESOLUTION_FAILED means a failed native invocation
or failed Git integration checks. FUNCTIONAL_FAILURE means a completed invocation
with valid Git integration but incorrect code. TIMEOUT takes precedence over
partial checks. Docker launch/cleanup/setup/binary failures are
INFRASTRUCTURE_ERROR. A broken evaluator is EVALUATION_ERROR when resolution
otherwise succeeded. Partial evaluation is retained for all statuses.
PROVIDER_ERROR uses validated public audit attribution when consistent with the
external process. The structured origin also distinguishes native Git, validation,
configuration, interruption and internal failures. Generic failures remain
unknown; there is no stderr keyword classifier. Missing/invalid audit evidence
does not invalidate functional success. See [audit observability](audit-observability.md).

Reports include every planned execution, completed/missing counts, every outcome,
duration median/range/population standard deviation, and available token/cost
statistics with coverage. Public counters and usage are imported only from a validated execution summary.
Complete observations and partial subtotals have separate distributions and
field-specific coverage. Exact HTTP requests, provider retries and cost remain
unavailable. Older/missing audits retain nulls, never fabricated zero. End-to-end success uses **all
planned** executions as denominator. Functional success among evaluable runs
uses executions with complete mandatory checks and passing Git checks; failed
invocations may still have independently evaluable code. Its numerator requires
passing mandatory validity/functional checks. Report both rates with their
numerators and denominators; failures/missing runs remain visible alongside them.

Grouping supports model, provider, git-ez version, scenario, difficulty and
operation. A missing version before executable inspection is `unavailable`.
Comparisons use matched scenario-operation pairs and check scenario/evaluation
revisions, initial Git state, operation, image/environment and relevant settings.
Intended model/provider/binary differences are comparison axes. Differing native
settings, timeout/check/network choices or missing executions are flagged.
Comparisons aggregate repetitions descriptively without significance claims or
an arbitrary quality score. For unambiguous model comparisons, use one profile
per campaign or filter designs to a consistent matched cohort; mixed-profile
campaigns remain useful for grouped reports, and compatibility checks are
conservative across all runs of each matched pair.

Execution and evaluation are separate observations. `execution_status` records
whether the process completed, timed out or failed; `evaluation_status` describes
the mandatory checks. The final `status` combines both. A successful evaluation
cannot erase a recorded infrastructure failure, including a failure detected
while preserving the repository.

`bench evaluate` appends an evaluation using the current tests and evaluator,
without reusing the original preflight constraint or changing resolution metadata.
The initial automatic evaluation remains pinned to its preflight. Comparisons
select an evaluation matching the original scenario, tests and evaluator revision;
a newer evaluation does not silently change a historical comparison.
