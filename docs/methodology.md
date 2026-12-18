# Test and benchmark methodology

The question is: **does git-ez complete an integration that preserves the intended
behavior of both branches?** Compilation alone, removal of conflict markers and
agreement with a reference file are insufficient.

## Three separate kinds of evidence

| Evidence | What runs | What it establishes |
| --- | --- | --- |
| Infrastructure tests | Python tests, optionally Docker and scripted endpoints | The harness records, isolates, evaluates and reports as expected |
| Scenario qualification | Native Git, a trusted reference and declared incorrect resolutions | The fixture is reproducible and its evaluator accepts/rejects the declared controls |
| Model benchmark | The actual git-ez binary and configured model, followed by independent evaluation | Observed integration outcomes for that exact corpus and configuration |

Passing the first two does not measure model quality. A scripted endpoint is a
test double, even when it exercises a real git-ez binary. Qualification cannot
prove that an evaluator catches every possible incorrect implementation.

## Designing a case

Each scenario supplies a fresh Git history, explicit merge/rebase operations,
a conflict expectation and hidden checks. Conflicts arise from native Git.
Behavioral checks cover existing behavior, upstream changes, feature changes,
interactions and boundaries. A clean-integration control exercises the native path.
Difficulty is descriptive; it never weights the score.

The reference is one known-correct integration, not a required implementation.
Negative controls include native side selections where appropriate and targeted
valid-but-incorrect implementations. For example, code that compiles but discards
one branch's feature must fail a functional check. Multi-stop rebases need valid
intermediate resolutions, not an early replacement with the final desired tree.

```sh
./bench qualify 004
./bench qualify --all
```

Qualification checks repeated initial states, native conflict expectations,
reference success and functional rejection of declared incorrect controls for
each operation. Requalify after changing setup, tests, references or images.
See [scenario authoring](scenarios.md) for the file and JSON contracts.

## Running an experiment

Fix the corpus, exact Linux git-ez binary, images, architecture, execution budgets,
visible checks and model settings. Review the campaign matrix with `--dry-run`,
then run the selected profiles. Each execution starts from a new repository.
The benchmark does not retry failed observations automatically. Within one
execution, git-ez can revise a proposal after a visible check exits with
code 1–125. Each revision starts from the previous worktree edits. The
`validationAttempts` setting limits attempts per proposal cycle, including
the first one (default 3). These attempts count as one benchmark run.

During resolution the container receives the prepared repository and selected
executable, but no hidden tests or reference assets. Evaluation runs afterward
on a disposable copy, without network access or provider credentials. Hidden
results are never fed back to repair the resolution. Public availability of the
fixtures remains a separate contamination limit.

## Reading the results

Success requires the git-ez invocation to succeed, the operation-specific Git
checks to pass, and all mandatory validity and functional checks to pass. Git
checks include a finished integration, no unresolved index, preserved target and
required ancestry. See [outcome definitions](results.md) for failures and precedence.

Report these two rates together, including their counts:

- **End-to-end success:** successful executions divided by all planned executions.
  Missing slots, timeouts and infrastructure/provider failures stay visible.
- **Functional success among evaluable runs:** executions passing mandatory
  validity/functional checks divided by runs with complete mandatory checks and
  passing Git checks. This describes code behavior separately from process success.

The latter can include a failed invocation whose resulting code is independently
evaluable; it does not erase the invocation failure. Missing observations are not
zeros. Token statistics distinguish complete, partial and unavailable measurements.
Costs and exact HTTP request/retry counts are unavailable. Duration medians and
variation are descriptive; successful-run medians can cover different cases.

Global comparison KPIs require a full-corpus plan for every profile. Individual
runs and deliberately filtered campaigns remain useful debugging experiments,
but are shown as partial. Interrupted full plans retain missing slots in their
denominators. No difficulty-weighted score or significance claim is produced.

## Sharing a benchmark

Generate the group report with `./bench groups` followed by `./bench report GROUP`.
Share its standalone HTML and JSON together with a short description containing:

- Corpus reference, scenario/case counts and any selection restrictions.
- Exact git-ez version and binary SHA-256, model IDs, provider routes and settings.
- Image identities, architecture, timeouts, tool budgets and visible checks.
- Planned/completed executions and repetitions, both success rates with counts,
  failure categories, and measurement coverage.
- Execution dates, qualification evidence and relevant limitations.

Retain raw execution/evaluation evidence privately for traceability. Reports can
contain endpoint names, diagnostics and local paths; review them before release.
Do not publish credentials, private source histories or an entire results tree
without inspection. Sanitization reduces accidental leakage but is not a guarantee.

Changing tests, fixtures, runtime identities or execution semantics can create a
new comparison reference. Re-evaluation appends evidence and does not silently
rewrite the original benchmark. See [comparison compatibility](comparisons.md).

The current corpus is synthetic and small. Repetitions do not turn it into a
representative sample of real repositories, and temperature zero does not ensure
identical model output. Report measured behavior within those bounds.
