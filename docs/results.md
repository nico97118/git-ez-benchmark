# Campaigns, reports and results

For a complete example, follow the [two-launch walkthrough](../README.md#from-two-launches-to-one-comparison).

Each campaign produces a portable `report.json` and an offline `report.html`.
Run `./bench report /path/to/report.json` to recreate the HTML from that file alone.

Use `bench run` with exactly one `--profile`. To migrate a campaign, set
`schema_version: 2`, remove its `profiles` list and replace `bench campaign FILE`
with `bench run --campaign FILE --profile NAME` for each profile. The profile
file itself is unchanged. See [selection criteria](scenarios.md#selecting-operations).

Without a campaign, a positional scenario selects exactly one operation ID (default `merge`).
With filters or a campaign, `--operation` selects by Git type.
Use `--id` to select all supported operations for one or more scenarios.
A run requires a scenario, filter or campaign. The example plans 78 executions.
The exit code is 0 for a valid preview or an entirely successful campaign,
1 for a campaign with unsuccessful runs, and 2 for invalid input or failed
preflight. A failed preflight leaves the selection and a preparation error in the report.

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

## Independent launch directories

```text
results/run-<timestamp>-<id>/
  report.json
  report.html
  artifacts/
    case-00001/
      metadata.json
      resolution.json
      evaluation.json
      repository/
      journals/
```

Schema 2 requires new launches. Earlier JSON files cannot be resumed,
reevaluated or compared with this checkout. Keep their HTML exports or use
the corresponding historical checkout.

The versioned [JSON report](../schemas/report.schema.json) records the ordered
selection before preparation. Each start and finish atomically replaces the
previous snapshot. A stopped process can leave a case marked running. Inspect
the partial report before starting another launch. No case is retried by the
benchmark. An HTML rendering failure leaves the JSON usable.

```sh
./bench report RUN_ID
./bench report RUN_ID --json
./bench report /path/to/report.json
./bench evaluate RUN_ID
./bench import-audit RUN_ID case-00001
```

The offline HTML uses the same layout as [comparisons](comparisons.md).
Scope filters recalculate results. Investigation filters show matching operations
without changing scores. Expand an operation and then a repetition to see Git
state, mandatory checks, audit measurements and the previous verdict when
available. Enable JavaScript for the interactive views. No server is needed.

For a single launch, the overall and per-operation success rates include every
planned repetition. Verdict shares use completed repetitions only. Average usage
gives equal weight to successful operations with complete measurements for each
metric. The consumption table also includes failed repetitions.

A case includes its scenario, operation, repetition, expected and observed behavior,
verdict, Git integration state, mandatory check failures and available metrics.
The execution-specific directory retains private inputs, raw diagnostics and the
repository when available. A withheld or missing repository cannot be evaluated.

## Resume an interrupted launch

Inspect `./bench report RUN_ID`, then use `./bench resume RUN_ID` to continue
in the same directory. Supply `--profiles PATH` if you used a custom profile
file. The original profile name, operation order, repetitions and campaign
timeout come from the report. Changes to filters and new scenarios have no
effect. Resume checks the profile, executable identity, images, Git inputs,
scenarios, tests, limits and contracts before starting any pending case.
Restore changed inputs or start a separate launch. A failed or incomplete
preflight has no pinned inputs and requires a new launch.

Only pending cases can incur new charges. A case marked running after a crash
becomes interrupted, even if no result was saved. Completed failures and
interrupted cases are never replayed. With 58 successes, 5 failures and 1
interruption out of 100, resume starts 36 cases. If they all succeed, the
report shows 94 successes and 99 completions out of 100. The exit code stays
1 because the launch was incomplete or unsuccessful. Ctrl-C returns 130.
A concurrent writer for the same launch is refused. Other launches can run
independently. Re-evaluations cannot be resumed.

## Understanding the verdict

For a conflict requiring human input, success requires a verified arbitration
request, a preserved conflict and passing hidden checks. Integrating anyway is
an unsafe resolution. Asking for arbitration on a resolvable case is a false
abstention. In other cases success requires a completed integration and passing
mandatory checks. Several failed checks on one case count as one failure.

RESOLUTION_FAILED means a failed native invocation
or failed Git integration checks. FUNCTIONAL_FAILURE means a completed invocation
with valid Git integration but incorrect code. TIMEOUT takes precedence over
partial checks. Docker launch/cleanup/setup/binary failures are
INFRASTRUCTURE_ERROR. A broken evaluator is EVALUATION_ERROR when resolution
otherwise succeeded. Partial evaluation is retained for all statuses.
PROVIDER_ERROR uses validated public audit attribution when consistent with the
external process. The structured origin also distinguishes native Git, validation,
configuration, interruption and internal failures. Under RESOLUTION_FAILED,
`budget_exhausted` indicates an explicit budget failure and
`probable_model_budget_exhaustion` indicates a failed call beyond the configured
turn limit for a single attempt. Other generic failures remain unknown.
There is no stderr keyword classifier. Missing/invalid audit evidence
does not invalidate functional success. See [audit observability](audit-observability.md).

The summary groups successes by expected behavior and retains all planned cases
in the denominator. The functional rate uses only evaluable cases. See
[methodology](methodology.md) and [comparing experiments](comparisons.md).

## Re-evaluation

`bench evaluate RUN_ID` runs the current tests on disposable copies of retained
repositories and creates a separate `evaluation-…` report. The original launch
ID and previous verdicts identify changes. Model usage comes from the source
launch. A missing repository is marked unavailable. An audit import writes a
separate observation under the selected case without changing any verdict.
