# Campaigns, reports and results

Each campaign produces a portable `report.json` and an offline `report.html`.
Run `./bench report /path/to/report.json` to recreate the HTML from that file alone.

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

A case includes its scenario, operation, repetition, expected and observed behavior,
verdict, Git integration state, mandatory check failures and available metrics.
The execution-specific directory retains private inputs, raw diagnostics and the
repository when available. A withheld or missing repository cannot be evaluated.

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
configuration, interruption and internal failures. Generic failures remain
unknown; there is no stderr keyword classifier. Missing/invalid audit evidence
does not invalidate functional success. See [audit observability](audit-observability.md).

The summary groups successes by expected behavior and retains all planned cases
in the denominator. The functional rate uses only evaluable cases. See
[methodology](methodology.md) and [reading reports side by side](comparisons.md).

## Re-evaluation

`bench evaluate RUN_ID` runs the current tests on disposable copies of retained
repositories and creates a separate `evaluation-…` report. The original launch
ID and previous verdicts identify changes. Model usage comes from the source
launch. A missing repository is marked unavailable. An audit import writes a
separate observation under the selected case without changing any verdict.
